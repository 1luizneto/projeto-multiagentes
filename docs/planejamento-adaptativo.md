# Planejamento adaptativo de testes

Agente planejador (Gemini) comparado com o script exaustivo e com regras
simples, seguindo o retorno da Sprint 0: *"se
incluírem planejamento adaptativo, comparem seu resultado com o script e com
regras simples. Avaliem se ele reduz testes ou melhora a seleção,
contabilizando seu custo e sua interferência nas medições."*

## A ideia

O script exaustivo testa todos os modelos em todos os itens. Uma estratégia
adaptativa testa em rodadas e, a cada rodada, decide **quais modelos
continuam** e **com quantos itens novos**. Se descartar cedo um modelo
claramente pior, gasta menos inferências. Se descartar cedo demais, pode
escolher o modelo errado.

Toda estratégia implementa a mesma interface (`decide(estado) -> decisão`) e
é avaliada pelo mesmo runner, com o mesmo critério de escolha final: maior
acurácia, com empate decidido pela menor latência mediana warm. Assim, o
script exaustivo, as regras simples e o agente LLM são comparáveis entre si.

## Avaliação offline por replay

Em vez de rodar os modelos de novo para cada estratégia, o
`ReplayEnvironment` responde aos testes com os resultados de uma rodada
exaustiva já gravada (`execucoes.csv`). Isso traz três vantagens:

- **Mesmos dados para todas as estratégias.** A diferença entre elas vem só
  das decisões.
- **Várias ordens de itens (sementes).** Mostra a variabilidade: uma
  estratégia pode acertar com uma ordem e errar com outra.
- **Sem interferência.** O planejamento não roda ao mesmo tempo que as
  medições de CPU e RAM. A interferência de um agente LLM rodando no mesmo
  host deve ser medida à parte, numa execução ao vivo.

A "verdade" é o ranking com todos os itens da rodada. Só faz sentido comparar
estratégias sobre uma rodada exaustiva.

## Estratégias implementadas

| Estratégia | Regra |
|---|---|
| `exaustivo` | Testa tudo. É o baseline do script. |
| `halving` | Começa com `--batch` itens. A cada rodada, mantém a melhor metade e dobra o número de itens. Para quando sobra um modelo. |
| `racing` | Testa em lotes fixos. Depois de `--min-items` itens, descarta o modelo cujo limite superior de Wilson (95%) da acurácia fica abaixo do limite inferior do melhor. Para quando sobra um modelo ou quando os itens acabam. |
| `agente` | Gemini decide a cada rodada, lendo as estatísticas observadas de cada modelo e justificando em texto. Ver abaixo. |

## O agente (Gemini)

A cada rodada, o agente recebe um prompt com o estado atual e responde em
JSON: quais modelos mantém, o tamanho do próximo lote, se deve parar e uma
justificativa. O estado traz, por modelo ativo:
- acertos e testes feitos;
- acurácia com o intervalo de Wilson;
- latência mediana;
- número de falhas.

O prompt não traz rótulos nem resultados que ainda não foram pedidos.

**Controles de segurança da decisão:**

| Controle | O que faz |
|---|---|
| Validação | A resposta precisa ser JSON no formato pedido. Nomes de modelos desconhecidos ou já descartados são ignorados. |
| Nunca descarta todos | Sem modelo válido em `manter`, a resposta é rejeitada. |
| Limite do lote | O lote fica entre `min_batch` (10) e o número de itens restantes. |
| Fallback | Se a chamada falha (rede, limite de requisições) ou a resposta é inválida, a rodada usa a decisão do racing. Isso fica registrado no motivo e contado em `fallbacks`. |
| Sem chamada inútil | A rodada 0 (sem dados) e o caso de um único modelo restante não chamam o LLM. |

**Custo contabilizado:** tokens (`usageMetadata.totalTokenCount`),
segundos de chamada, número de chamadas e de fallbacks, tanto por execução
quanto no resumo. Usa `temperature=0` e o modelo de `GEMINI_MODEL`.

**Interferência:** no replay, o agente não roda junto com as medições,
então não há interferência. Numa execução ao vivo, ele roda na nuvem: o
único efeito no host é a chamada HTTP do orquestrador, que já é medida pelo
overhead do RNF-01.

## O que é medido (por estratégia, média sobre as sementes)

| Coluna | Significado |
|---|---|
| `taxa_escolha_correta` | Fração das sementes em que escolheu o mesmo modelo que o exaustivo |
| `perda_acuracia_media` / `_max` | Acurácia do melhor menos a do escolhido, ambas na amostra completa |
| `testes_medio`, `economia_testes_pct_media` | Inferências pedidas e economia em relação ao exaustivo |
| `tempo_inferencia_s_medio` | Soma das latências das inferências pedidas |
| `custo_tokens_agente_medio`, `custo_segundos_agente_medio` | Custo das decisões (zero para regras simples) |

Falha e timeout contam como erro. A latência mediana usa só inferências warm.

## Como rodar

Depois de uma rodada exaustiva (`run_classification_benchmark`):

```bash
docker compose exec backend python manage.py simulate_planning /reports/classif-sprint03/run-1/execucoes.csv --seeds 30
```

Com o agente, que precisa de `GEMINI_API_KEY` no `.env` e de internet:

```bash
docker compose exec backend python manage.py simulate_planning /reports/classif-sprint03/run-1/execucoes.csv --seeds 30 --agent --agent-seeds 5
```

Cada semente do agente faz poucas chamadas (uma por rodada a partir da
segunda), então 5 sementes ficam em algumas dezenas de chamadas.

Saídas, na mesma pasta do `execucoes.csv`:

| Arquivo | Conteúdo |
|---|---|
| `simulacao_resumo.csv` | uma linha por estratégia |
| `simulacao.csv` | uma linha por estratégia × semente |
| `simulacao_decisoes.json` | cada decisão tomada, com a justificativa |
| `agente_log.jsonl` | com `--agent`: cada prompt enviado, a resposta bruta do Gemini, a decisão aplicada e o custo |

## Resultado com dados sintéticos (só para validar a mecânica)

São 3 modelos com acurácia de 85%, 70% e 50%, 200 itens e 200 sementes:

| Estratégia | Escolha correta | Perda média | Economia de testes |
|---|---|---|---|
| exaustivo | 100% | 0 | 0% |
| halving | 98% | 0,003 | 77% |
| racing | 100% | 0 | 55% |

O halving economiza mais, mas às vezes descarta o melhor modelo por ruído de
amostra pequena. O racing é mais conservador. Quando os modelos estão
empatados, o racing não consegue separá-los e acaba testando tudo, o que é o
comportamento correto. Os números reais virão da rodada do B2W.

## Código

| Parte | Onde |
|---|---|
| Ambiente de replay e observações | `Backend/benchmarks/classification/planning/environment.py` |
| Políticas e estatísticas (Wilson, ranking) | `Backend/benchmarks/classification/planning/policies.py` |
| Runner, métricas e resumo | `Backend/benchmarks/classification/planning/runner.py` |
| Agente Gemini, validação e fallback | `Backend/benchmarks/classification/planning/agent.py` |
| Comando | `Backend/benchmarks/management/commands/simulate_planning.py` |
| Testes (18 + 19 do agente, com LLM falso) | `Backend/tests/benchmarks/test_planning.py`, `test_planning_agent.py` |

## Próximos passos

1. Rodar o B2W exaustivo (300 itens × 3 modelos) e aplicar `simulate_planning --agent` sobre ele.
2. Comparar as quatro estratégias: escolha correta, economia de testes e custo do agente. A pergunta é se o agente vale o custo em relação ao racing, que é gratuito.
3. Uma execução ao vivo com o agente decidindo durante o benchmark, para medir o overhead real.
