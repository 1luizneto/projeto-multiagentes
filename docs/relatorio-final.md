# Relatório final — Seleção de SLMs para dispositivos de borda com planejamento adaptativo

## 1. Problema

Escolher um modelo de linguagem pequeno (SLM) para rodar num dispositivo de
borda exige comparar modelos **nas mesmas restrições de hardware** do
dispositivo, e não só pela velocidade ou pela memória. A aplicação simula um
dispositivo de borda num computador comum, rodando cada modelo dentro de um
container Docker limitado a um perfil de CPU e RAM, e mede, para cada modelo:

- **qualidade** numa tarefa com gabarito: classificação de sentimento de
  avaliações de produtos em português (B2W-Reviews01), em positivo, neutro ou
  negativo;
- **custo**: latência warm e cold, tokens por segundo, pico de RAM e uso de
  CPU;
- **robustez**: respostas inválidas, falhas e timeouts.

Testar todos os modelos em todos os itens é caro. Por isso, a segunda parte
do problema é **decidir quais testes fazer**: um agente planejador (LLM)
acompanha os resultados parciais e descarta cedo os modelos que claramente
não vão ganhar.

**Resultado satisfatório:**
1. uma recomendação reproduzível do melhor modelo para o perfil, com
   acurácia, F1 macro, latência e RAM medidos com configuração fixa;
2. um planejador que **reduz o número de testes sem trocar o modelo
   escolhido** em relação ao teste exaustivo, com o custo dele contabilizado e
   comparado ao de regras simples.

## 2. Arquitetura da solução

**Componentes:**

| Componente | Papel |
|---|---|
| Backend (Django + DRF) | Orquestra os benchmarks, guarda configurações e resultados (SQLite) e expõe a API REST |
| Executor de benchmark | Para cada célula modelo × perfil × item, sobe um container Ollama **restrito ao perfil** (vCPUs e RAM) pelo `docker.sock`, roda a inferência e separa a primeira inferência (cold, inclui o carregamento) das seguintes (warm). Registra falhas, OOM e timeouts. |
| Coleta de métricas | Latência, TTFT e tokens/s vindos do Ollama. RAM e CPU amostradas durante a inferência. Versões do Docker e do Ollama e parâmetros de geração gravados por rodada. |
| Tarefa de classificação | Amostra fixa e balanceada do B2W (300 itens, semente 42, SHA-256), prompt fixo, normalização determinística da resposta em rótulo e métricas sem LLM juiz. Gera o relatório CSV. |
| Planejamento adaptativo | Estratégias que decidem a cada rodada quais modelos continuam e com quantos itens: **exaustivo** (baseline), **halving**, **racing** (intervalo de Wilson de 95%) e o **agente Gemini**. Todas têm a mesma interface e o mesmo critério de escolha final. |
| Agente planejador (Gemini) | Lê as estatísticas observadas de cada modelo e decide em JSON: quais modelos manter, o tamanho do próximo lote, se para, e uma justificativa. Tem controles: validação da resposta, nunca descarta todos os modelos, lote limitado e fallback para o racing em erro. O custo em tokens, segundos, chamadas e fallbacks é contabilizado. |
| Frontend (Next.js) | Dashboard para configurar benchmarks e ver os resultados. É secundário nesta entrega. |

**Interação:** o benchmark de classificação é um benchmark comum do
executor, com um prompt por item. A rodada exaustiva gera `execucoes.csv`.
O planejamento é avaliado por **replay**: cada estratégia "pede" testes a um
ambiente que responde com os resultados já gravados, com várias ordens de
itens (sementes).

**Justificativa das escolhas:**

- **Métricas determinísticas em vez de LLM juiz.** A primeira versão usava o
  Gemini para dar nota a respostas livres. Essa nota é subjetiva, varia entre
  chamadas e depende de um serviço externo. Com classificação e gabarito, a
  acurácia é exata e reproduzível. Essa foi a recomendação da Sprint 0.
- **Replay para comparar estratégias.** Todas as estratégias são comparadas
  sobre os mesmos dados, então a diferença vem só das decisões. Isso permite
  várias sementes sem rodar os modelos de novo, e o planejamento não
  interfere nas medições de CPU e RAM.
- **Gemini fora do host.** Um planejador local disputaria CPU com os
  containers medidos. Na nuvem, o único efeito no host é uma chamada HTTP.
- **Regras simples como referência obrigatória.** O agente só se justifica se
  for melhor, ou igual e mais barato, que o halving ou o racing, que não
  custam nada.

## 3. Avaliação e resultados

**Configuração fixa:**
- modelos `llama3.2:1b`, `qwen2.5:1.5b` e `gemma2:2b`, todos na versão instruct com a mesma quantização (Q4_K_M);
- perfil `2cpu-4gb`;
- `temperature=0`, `seed=42`, `num_ctx=2048`, `num_predict=10`;
- timeout de 120 s;
- 300 itens (100 por rótulo).

O ambiente foi um Mac Apple Silicon com Docker Desktop: VM Linux, inferência
só em CPU.

### 3.1 Qualidade e custo por modelo (rodada exaustiva)

900 inferências em 144 min; 899 concluídas, 1 falha, nenhuma resposta
inválida e nenhum timeout (`reports/classif-final/run-1/`).

| Modelo (Q4_K_M) | Acurácia (IC 95%) | F1 macro | F1 neutro | Warm p50 | Cold | Pico RAM | Falhas |
|---|---|---|---|---|---|---|---|
| gemma2:2b | **0,679** (0,62–0,73) | **0,623** | 0,30 | 16,1 s | 28,5 s | 4096 MB (teto) | 1 OOM |
| qwen2.5:1.5b | 0,650 (0,59–0,70) | 0,559 | 0,14 | 8,0 s | 22,5 s | 1767 MB | 0 |
| llama3.2:1b | 0,370 (0,32–0,43) | 0,237 | 0,00 | **5,4 s** | 13,6 s | 1739 MB | 0 |

- O **gemma2** tem a maior acurácia, mas encostou no limite de 4 GB do perfil
  em 176 das 300 execuções e foi encerrado uma vez por OOM, o que forçou uma
  segunda carga (cold) do modelo.
- O **qwen2.5** fica 2,9 pontos atrás, com metade da latência e 43% da RAM.
  Os intervalos de confiança dos dois se sobrepõem.
- O **llama3.2** responde "negativo" para quase tudo: 285 das 300 respostas.
- Os três erram principalmente na classe **neutra**: o neutro vira positivo
  ou negativo.

### 3.2 Estratégias de planejamento (replay, 30 sementes; agente com 5)

"Escolha correta" significa escolher o mesmo modelo que o exaustivo
(gemma2). "Tempo" é a soma das latências dos testes feitos
(`reports/classif-final/planejamento/`).

| Estratégia | Escolha correta | Perda média de acurácia | Testes | Economia de testes | Tempo de inferência |
|---|---|---|---|---|---|
| Exaustivo (script) | 100% | 0 | 900 | 0% | 8631 s |
| Halving (regra) | 73% | 0,007 (máx. 0,027) | 140 | 84% | 1502 s (−83%) |
| Racing (regra) | **100%** | 0 | 653 | 27% | 7313 s (−15%) |
| Agente Gemini | *pendente* | | | | |

- O **racing** descarta o llama3.2 cedo, mas não consegue separar gemma2 e
  qwen2.5 com confiança de 95%, então testa os dois até o fim.
- O **halving** decide com poucos itens: nas 8 sementes em que errou,
  escolheu o qwen2.5, perdendo 2,9 pontos de acurácia.
- O agente não foi executado nesta rodada porque a chave do Gemini não estava
  configurada. O comando com `--agent` está pronto (seção de execução).

### 3.3 Esperado × observado

| Esperado | Observado |
|---|---|
| Modelo maior, mais acurado | Confirmado: gemma2 > qwen2.5 > llama3.2, mas a distância entre os dois primeiros está dentro do ruído |
| 4 GB sobram para modelos até 2B | Falso para o gemma2: ele vive no teto do perfil e sofreu OOM |
| Quantizações padrão do Ollama são comparáveis | Falso: as tags padrão misturavam Q8_0, Q4_K_M e Q4_0; foi preciso fixar Q4_K_M (achado do teste rápido) |
| Planejamento adaptativo economiza muito sem errar | Depende da distância entre os modelos: nos dados sintéticos o racing economizou 55%; nos reais, só 27%, porque os dois melhores estão próximos |
| Halving é bom o bastante | Economiza muito, mas troca o vencedor em 27% das ordens |

**Comparação decisiva:** o racing é a única estratégia que nunca trocou o
modelo escolhido e ainda economizou 27% dos testes e 15% do tempo. O halving
economiza 84%, mas erra em 1 de cada 4 ordens.

## 4. Limitações encontradas

- **Hardware simulado num Mac:** inferência só em CPU dentro da VM do Docker
  Desktop. Temperatura, clock e throttling não ficam disponíveis, e CPU e RAM
  são medidos na VM. Os números não valem para um dispositivo real.
- **Um perfil e uma tarefa:** a recomendação vale para `2cpu-4gb` e
  classificação de sentimento.
- **Uma medição cold por modelo por rodada:** o container é reaproveitado.
- **Ruído no rótulo:** a nota do cliente às vezes avalia a entrega, não o
  produto.
- **Classe neutra:** a nota 3 mistura elogios e críticas.
- **Agente avaliado só em replay:** o overhead de uma execução ao vivo não foi
  medido.
- **Critério de escolha só por acurácia:** o vencedor (gemma2) é o modelo
  que estourou a memória. Num dispositivo real, o qwen2.5 provavelmente seria
  a melhor escolha.
- **Racing com modelos próximos:** quando a diferença é menor que o
  intervalo de confiança, o racing vira quase exaustivo.
- **Halving com amostra pequena:** decide cedo demais e erra em 27% das
  ordens.
- **Agente não avaliado com dados reais** por falta da chave do Gemini nesta
  entrega.

## 5. Propostas de evolução

1. **Critério multiobjetivo:** escolher pelo melhor equilíbrio entre
   acurácia, latência e RAM, ou descartar modelos que encostam no teto de
   memória. Com isso, o qwen2.5 venceria.
2. **Parar por equivalência prática:** encerrar o racing quando o intervalo
   da diferença ficar dentro de uma margem (por exemplo, 3 pontos) e escolher
   o mais barato. Nos dados reais, isso cortaria a maior parte dos testes
   restantes.
3. **Avaliar o agente Gemini** sobre a rodada real e medir o overhead dele ao
   vivo, comparando com o racing.
4. **Mais perfis e repetições:** rodar `1cpu-2gb` e `4cpu-8gb` e repetir
   itens para medir a variância, num Linux com acesso à temperatura e ao
   clock.
5. **Prompt com exemplos (few-shot)** para melhorar a classe neutra, que é o
   principal erro dos três modelos.

---

**Código:** https://github.com/1luizneto/projeto-multiagentes (branch
`sprint-03-classificacao`)

**Execução** (precisa do Docker; os comandos rodam dentro do container do
backend):

```bash
cp .env.example .env
docker compose up -d --build backend
docker compose exec backend python manage.py setup_classification_benchmark --name classif-final
docker compose exec backend python manage.py run_classification_benchmark --name classif-final
docker compose exec backend python manage.py simulate_planning /reports/classif-final/run-1/execucoes.csv --seeds 30 --agent --agent-seeds 5
```

A opção `--agent` exige `GEMINI_API_KEY` no `.env`. Os relatórios saem em
`reports/`. Detalhes em `docs/sprint-03.md` e `docs/planejamento-adaptativo.md`.

**Vídeo:** **[PREENCHER link do Google Drive]**
