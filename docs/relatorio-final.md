# Relatório final — Seleção de SLMs para dispositivos de borda com planejamento adaptativo

**Autores:** Luiz Oliveira de Souza Neto e Gabriel Domingos de Medeiros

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

Testar tudo é caro, então a segunda parte do problema é **decidir quais
testes fazer**: um agente planejador (LLM) descarta cedo os modelos que não
vão ganhar.

**Resultado satisfatório:**
1. uma recomendação reproduzível do melhor modelo para o perfil, com
   acurácia, F1 macro, latência e RAM medidos com configuração fixa;
2. um planejador que **reduz o número de testes sem trocar o modelo
   escolhido** em relação ao teste exaustivo, com o custo dele contabilizado e
   comparado ao de regras simples.

**Do projeto original à versão da disciplina.** O projeto começou como uma
plataforma genérica de benchmark de SLMs, com prompts livres e nota dada
pelo Gemini. As mudanças seguem o feedback da Sprint 0:

| Pedido do professor | Antes | Depois |
|---|---|---|
| Uma tarefa com medida de qualidade | Prompts livres, nota do LLM juiz (subjetiva) | Sentimento com gabarito (B2W, 300 itens balanceados), acurácia e F1 exatos |
| Executor, 3 modelos, 1 perfil, CSV | Muitos modelos e perfis, resultado só na tela | llama3.2, qwen2.5 e gemma2 em `2cpu-4gb`, com relatório CSV e manifesto |
| Fixar versões, quantização, prompt, contexto e saída | Tags padrão do Ollama | Tudo fixo e gravado. As tags padrão misturavam Q8_0, Q4_K_M e Q4_0, então todos foram para Q4_K_M |
| Separar warm e cold, registrar falhas | Misturados | Separados. OOM e timeouts registrados como erro |
| Planejamento comparado ao script e a regras, com custo | Não existia | Exaustivo × halving × racing × agente Gemini, com custo do agente |
| Não interferir nas medições | — | Agente na nuvem, avaliado por replay dos dados gravados |
| Olhar o DeepEval | — | Dispensado: com gabarito a métrica é exata e não precisa de juiz |

## 2. Arquitetura da solução

| Componente | Papel |
|---|---|
| Backend (Django + DRF) | Orquestra os benchmarks, guarda configurações e resultados (SQLite) e expõe a API REST |
| Executor (agente executor) | Para cada modelo × perfil × item, sobe um container Ollama **restrito ao perfil** (vCPUs e RAM), roda a inferência, separa cold de warm, mede latência, tokens/s, RAM e CPU e registra falhas, OOM e timeouts |
| Tarefa de classificação | Amostra fixa do B2W (300 itens, semente 42, SHA-256), prompt fixo, normalização determinística da resposta e métricas sem LLM juiz; gera o CSV |
| Planejamento adaptativo | Mesma interface para **exaustivo** (baseline), **halving**, **racing** (Wilson 95%) e **agente Gemini**, que decide em JSON quem continua, o próximo lote e se para, com validação, fallback para o racing e custo contabilizado |
| Frontend (Next.js) | Dashboard dos resultados: respostas por item e matriz comparativa com fronteira de Pareto |

**Interação:** o benchmark de classificação é um benchmark comum do
executor, com um prompt por item. A rodada exaustiva gera `execucoes.csv`.
O planejamento é avaliado por **replay**: cada estratégia "pede" testes a um
ambiente que responde com os resultados já gravados, com várias ordens de
itens (sementes).

**Justificativa das escolhas:**

- **Métricas determinísticas em vez de LLM juiz:** a nota do Gemini era
  subjetiva e variava entre chamadas; com gabarito, a acurácia é exata e
  reproduzível (recomendação da Sprint 0).
- **Replay para comparar estratégias:** todas decidem sobre os mesmos dados,
  com várias sementes, sem rodar os modelos de novo e sem interferir nas
  medições.
- **Gemini fora do host:** um planejador local disputaria CPU com os
  containers medidos.
- **Regras simples como referência:** o agente só se justifica se for melhor,
  ou igual e mais barato, que o halving ou o racing, que não custam nada.

## 3. Avaliação e resultados

**Configuração fixa:** `llama3.2:1b`, `qwen2.5:1.5b` e `gemma2:2b` (instruct,
Q4_K_M), perfil `2cpu-4gb`, `temperature=0`, `seed=42`, `num_ctx=2048`,
`num_predict=10`, timeout de 120 s e 300 itens (100 por rótulo). Ambiente: Mac
Apple Silicon com Docker Desktop (VM Linux, só CPU).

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
- O **llama3.2** responde "negativo" em 285 das 300. Os três erram
  principalmente na classe **neutra**.

**Caso representativo (b2w-0011):** "o celular até o momento tem atendido as
minhas necessidades" (nota 3, neutro). O gemma2 acerta (neutro, 19,7 s), o
qwen2.5 responde positivo (9,7 s) e o llama3.2, negativo (4,0 s). Num só item
aparecem a dificuldade do neutro e a troca entre qualidade e latência.

### 3.2 Estratégias de planejamento (replay, 30 sementes; agente com 5)

"Escolha correta" significa escolher o mesmo modelo que o exaustivo
(gemma2). "Tempo" é a soma das latências dos testes feitos
(`reports/classif-final/planejamento/`).

| Estratégia | Escolha correta | Perda média de acurácia | Testes | Economia | Tempo de inferência |
|---|---|---|---|---|---|
| Exaustivo (script) | 100% | 0 | 900 | 0% | 8631 s |
| Halving (regra) | 73% | 0,007 (máx. 0,027) | 140 | 84% | 1502 s (−83%) |
| Racing (regra) | **100%** | 0 | 653 | 27% | 7313 s (−15%) |
| Agente Gemini (5 sem.) | **100%** | 0 | 632 | 30% | 7200 s (−17%) |

- O **racing** descarta o llama3.2 cedo, mas não separa gemma2 e qwen2.5
  com 95% de confiança e testa os dois até o fim. O **halving**, nas 8
  sementes em que errou, escolheu o qwen2.5 (−2,9 pontos).
- O **agente** (`gemini-3.6-flash`, temperatura 0) descartou o llama3.2 na
  primeira decisão e manteve os outros dois, porque "os intervalos de
  confiança ainda se sobrepõem". Custo por execução: 6 chamadas, ~8,5 mil
  tokens e 56 s de espera; 4 das 30 chamadas caíram no fallback (503).
- **Agente × racing nas mesmas 5 sementes:** 632 contra 660 testes e 7200 s
  contra 7355 s. Descontados os 56 s do agente, o ganho líquido é de ~100 s,
  cerca de 1% do tempo do exaustivo.

### 3.3 Esperado × observado

| Esperado | Observado |
|---|---|
| Maior é mais acurado | Confirmado (gemma2 > qwen2.5 > llama3.2), mas os dois primeiros estão dentro do ruído |
| 4 GB bastam até 2B | Falso: o gemma2 vive no teto do perfil e sofreu OOM |
| Tags padrão comparáveis | Falso: misturavam Q8_0, Q4_K_M e Q4_0; foi preciso fixar Q4_K_M |
| Planejar economiza sem errar | Racing não erra, mas economiza só 27% (55% nos dados sintéticos), porque os dois melhores estão próximos; halving economiza 84%, mas erra 27% |
| Agente supera as regras | Empata com o racing na decisão; o ganho líquido é marginal |

**Comparação decisiva:** racing e agente nunca trocaram o modelo escolhido.
O halving economiza 84%, mas erra em 1 de cada 4 ordens. O agente economizou
um pouco mais que o racing (30% contra 27% dos testes), mas o ganho líquido,
cerca de 1% do tempo, mal paga as chamadas ao Gemini e traz a dependência de
um serviço externo, que falhou em 13% das chamadas. Neste cenário, com dois
modelos quase empatados, **o racing, que é gratuito e determinístico, é a
melhor escolha**. O agente só seria vantajoso se usasse informação que a
regra não usa, como a latência e a RAM.

## 4. Limitações encontradas

- **Hardware simulado num Mac:** só CPU, dentro da VM do Docker Desktop, sem
  temperatura, clock ou throttling; CPU e RAM medidos na VM. Os números não
  valem para um dispositivo real, e a recomendação vale só para `2cpu-4gb` e
  esta tarefa.
- **Critério só por acurácia:** o vencedor (gemma2) é o modelo que estourou a
  memória; num dispositivo real, o qwen2.5 seria a melhor escolha.
- **Classe neutra e ruído no rótulo:** a nota 3 mistura elogios e críticas, e
  a nota às vezes avalia a entrega, não o produto. Nenhum modelo passa de
  19% nos neutros.
- **Regras com desempenho insatisfatório:** o racing vira quase exaustivo
  quando os modelos estão mais próximos que o intervalo de confiança; o
  halving decide cedo demais e erra em 27% das ordens.
- **Agente pouco avaliado:** só em replay (o overhead ao vivo não foi
  medido) e com 5 sementes, contra 30 das regras.
- **Dependência do Gemini:** 13% das chamadas falharam (503); sem o fallback,
  o agente teria travado o benchmark.

## 5. Propostas de evolução (em ordem de prioridade)

1. **Critério multiobjetivo** (acurácia, latência e RAM, descartando quem
   encosta no teto de memória). **Motivo:** o vencedor por acurácia, o
   gemma2, estourou a memória do perfil e teve OOM; para o dispositivo, a
   escolha prática é o qwen2.5, e o critério atual não enxerga isso.
2. **Parar por equivalência prática:** encerrar o racing quando o intervalo
   da diferença ficar dentro de uma margem (por exemplo, 3 pontos) e escolher
   o mais barato. **Motivo:** com gemma2 e qwen2.5 a 2,9 pontos, o racing
   economizou só 27% e virou quase exaustivo.
3. **Dar ao agente o que a regra não vê** (latência, RAM e teto do perfil) e
   medir o overhead dele ao vivo. **Motivo:** com a mesma informação do
   racing, o agente só empatou, com ganho líquido de ~1% e 13% de falhas do
   Gemini.
4. **Prompt com exemplos (few-shot).** **Motivo:** a classe neutra é o
   principal erro dos três modelos (no máximo 19 de 100 acertos).
5. **Mais perfis e repetições** (`1cpu-2gb`, `4cpu-8gb`), num Linux com
   acesso à temperatura e ao clock. **Motivo:** a recomendação atual vale só
   para um perfil simulado num Mac.


**Código:** https://github.com/1luizneto/projeto-multiagentes

**Execução** (precisa do Docker; `--agent` exige `GEMINI_API_KEY` no `.env`; relatórios em `reports/`):

```bash
cp .env.example .env
docker compose up -d --build backend
docker compose exec backend python manage.py setup_classification_benchmark --name classif-final
docker compose exec backend python manage.py run_classification_benchmark --name classif-final
docker compose exec backend python manage.py simulate_planning \
  /reports/classif-final/run-1/execucoes.csv --seeds 30 --agent --agent-seeds 5
```

**Vídeo:** **[PREENCHER link do Google Drive]**
