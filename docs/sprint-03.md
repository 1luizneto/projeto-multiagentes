# Sprint 03 — Qualidade objetiva com classificação de sentimento

## Necessidade identificada

A versão herdada (edge-computing-llm) mede bem **velocidade e recursos**
(latência, tokens/s, RAM, CPU, cold e warm start), mas a **qualidade** depende
de um LLM juiz (Gemini) avaliando respostas livres. Essa avaliação é
subjetiva, pode variar entre chamadas, depende de um serviço externo e não
permite dizer com segurança qual modelo é o melhor. Esse foi o ponto central
do retorno da Sprint 0: "velocidade e memória não bastam para recomendar o
melhor modelo".

## Evolução escolhida e justificativa

Uma **tarefa de classificação de sentimento com respostas de referência** e
métricas determinísticas. É o caminho "mecanismos para compreender e medir o
comportamento do sistema" do enunciado.

- **Medida objetiva:** a resposta do modelo é comparada ao rótulo
  (`positivo`/`neutro`/`negativo`), sem juiz. Acurácia e F1 macro são
  reproduzíveis.
- **Recorte viável:** 3 modelos, 1 perfil e relatório CSV, como o professor
  recomendou começar.
- **Reaproveita o executor existente:** containers restritos, cold e warm
  start, timeout e registro de falhas. O experimento vira um benchmark comum,
  com um prompt por avaliação.
- **Base para a próxima sprint:** o agente de planejamento adaptativo precisa
  dessas métricas para decidir o que cortar, e o script exaustivo desta
  sprint é o baseline com que ele será comparado.

**Por que não o DeepEval agora:** com rótulos fechados, a comparação é exata
e acurácia e F1 saem em poucas linhas. As métricas do DeepEval são, em sua
maioria, baseadas em LLM juiz. Isso traria de volta custo, variabilidade e,
se o juiz rodasse local, interferência nas medições de CPU e RAM. Ele pode
voltar a fazer sentido numa tarefa de texto livre.

## O que foi implementado

| Parte | Onde |
|---|---|
| Amostra fixa e balanceada: 300 avaliações (100 por rótulo), semente 42, versionada com SHA-256 | `Backend/benchmarks/classification/data/` |
| Gerador determinístico da amostra a partir do CSV completo do B2W | `manage.py build_b2w_sample` |
| Mapeamento nota → rótulo (1–2 negativo, 3 neutro, 4–5 positivo) e normalização da resposta | `classification/labels.py` |
| Métricas: acurácia, F1 macro, P/R/F1 por classe, matriz de confusão, taxa de respostas inválidas | `classification/metrics.py` |
| Montagem do benchmark com configuração fixa | `classification/experiment.py`, `manage.py setup_classification_benchmark` |
| Execução e relatório CSV | `manage.py run_classification_benchmark`, `manage.py export_classification_report` |
| Testes automatizados (48) | `Backend/tests/benchmarks/test_classification.py` |

### Configuração fixada em toda rodada

| Item | Valor |
|---|---|
| Modelos | `llama3.2:1b-instruct-q4_K_M`, `qwen2.5:1.5b-instruct-q4_K_M`, `gemma2:2b-instruct-q4_K_M`: mesma quantização (Q4_K_M) para os três. As tags padrão do Ollama misturam Q8_0, Q4_K_M e Q4_0. O digest e a quantização vão para o manifesto. |
| Perfil | `2cpu-4gb` (2 vCPUs, 4 GB) |
| Prompt | template fixo em `classification/dataset.py` (`PROMPT_TEMPLATE`) |
| Geração | `temperature=0`, `seed=42`, `num_ctx=2048`, `num_predict=10`, `top_k=40`, `top_p=0.9`, `repeat_penalty=1.1` |
| Repetições | 1 por item (com temperatura 0 a resposta é a mesma, e cada modelo gera centenas de amostras warm) |
| Timeout | 120 s por inferência |

### Regras de avaliação

- **Normalização:** procura os radicais `posit`/`neutr`/`negat` na resposta
  (sem acentos, aceita PT e EN). Se encontrar exatamente um rótulo, é ele.
  Se não encontrar nenhum, ou encontrar mais de um ("positivo ou neutro"), a
  resposta é **inválida** e conta como erro. Nunca há adivinhação.
- **`acuracia`:** calculada sobre as execuções concluídas.
- **`acuracia_sobre_total`:** calculada sobre todos os itens, com falha e
  timeout também contando como erro.
- **Warm × cold:** cold é a primeira inferência do modelo no container do
  perfil (inclui o carregamento, ver `carregamento_cold_medio_ms`). Warm é a
  inferência com o modelo já residente. Latência e tokens/s do resumo usam só
  as execuções warm.
- **Falhas e timeouts:** são contados separadamente por modelo e aparecem
  linha a linha em `execucoes.csv`, com a mensagem de erro.

## Como rodar

Precisa do Docker Desktop ligado. O executor sobe containers Ollama restritos
pela rede `edge-net`, então os comandos rodam **dentro do container do
backend**.

```bash
make up
```

Teste rápido (30 itens × 3 modelos). Baixa os modelos que faltarem:

```bash
docker compose exec backend python manage.py setup_classification_benchmark --name classif-smoke --limit 30
```

```bash
docker compose exec backend python manage.py run_classification_benchmark --name classif-smoke
```

Rodada completa (300 itens × 3 modelos):

```bash
docker compose exec backend python manage.py setup_classification_benchmark --name classif-sprint03
```

```bash
docker compose exec backend python manage.py run_classification_benchmark --name classif-sprint03
```

O relatório sai em `reports/<nome>/run-<n>/`, na raiz do repositório:

| Arquivo | Conteúdo |
|---|---|
| `resumo.csv` | uma linha por modelo × perfil: qualidade, falhas, latência warm/cold, RAM, CPU |
| `execucoes.csv` | uma linha por execução: resposta bruta, rótulo previsto, acerto, métricas |
| `confusao.csv` | matriz de confusão (inclui a coluna `invalido`) |
| `manifesto.json` | amostra e SHA-256, prompt, parâmetros, versões de Docker/Ollama, digest e quantização dos modelos, duração |

Para regerar os CSVs sem rodar de novo: `export_classification_report --name <nome>`.

## Evidências

- **Testes:** `pytest tests/benchmarks/test_classification.py
  test_planning.py test_planning_agent.py` (88 testes, sem precisar de
  Docker).
- **Teste rápido:** `reports/classif-smoke/run-1/` (30 itens, tags padrão).
  Revelou que as tags padrão misturavam quantizações (Q8_0, Q4_K_M, Q4_0),
  o que levou a fixar Q4_K_M nos três modelos.
- **Rodada completa:** `reports/classif-final/run-1/` (300 itens × 3 modelos,
  144 min, 899/900 concluídas, 1 OOM do gemma2):

  | Modelo | Acurácia | F1 macro | Warm p50 | Pico RAM |
  |---|---|---|---|---|
  | gemma2:2b | 0,679 | 0,623 | 16,1 s | 4096 MB (teto) |
  | qwen2.5:1.5b | 0,650 | 0,559 | 8,0 s | 1767 MB |
  | llama3.2:1b | 0,370 | 0,237 | 5,4 s | 1739 MB |

- **Planejamento:** `reports/classif-final/planejamento/` (ver
  `planejamento-adaptativo.md`).

## Limitações e próximos passos

- **Uma amostra cold por modelo:** o container é reaproveitado, então cada
  modelo tem uma medição cold por rodada. Para comparar cold start com
  rigor, é preciso repetir com o container recriado.
- **Ruído no rótulo:** a nota do cliente às vezes avalia a entrega e não o
  produto ("ainda não recebi" com nota 1). Isso limita a acurácia máxima
  possível para todos os modelos.
- **Classe neutra difícil:** a nota 3 mistura elogios e críticas. É
  esperado que todos os modelos errem mais nela, e é justamente o que
  diferencia os modelos.
- **Um único perfil e uma única tarefa:** a recomendação vale para esse
  recorte.
- **Próxima sprint:** um agente de planejamento adaptativo que decide os
  próximos testes a partir dos resultados parciais (por exemplo, descartar
  cedo um modelo muito abaixo dos outros). Ele será comparado com este
  script exaustivo e com regras simples, contabilizando o custo e a
  interferência do próprio agente nas medições.
