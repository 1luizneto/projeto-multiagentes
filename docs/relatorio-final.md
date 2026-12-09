# Relatório final — Seleção de SLMs para dispositivos de borda com planejamento adaptativo

> Rascunho. As seções 3, 4 e 5 recebem os números da rodada completa
> (marcados com **[PREENCHER]**).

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

**[PREENCHER]** com os dados de `resumo.csv`: acurácia, F1 macro, taxa de
respostas inválidas, falhas, latência warm mediana, cold, RAM.

### 3.2 Estratégias de planejamento (replay, 30 sementes; agente com 5)

**[PREENCHER]** com os dados de `simulacao_resumo.csv`: escolha correta,
perda de acurácia, testes e economia, custo do agente.

### 3.3 Esperado × observado

**[PREENCHER]**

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
- **[PREENCHER]** onde cada estratégia falhou nos resultados.

## 5. Propostas de evolução

**[PREENCHER]** com base nos resultados.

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
