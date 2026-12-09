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
comportamento correto.

## Resultado com a rodada real do B2W

São 3 modelos Q4_K_M, 300 itens, perfil `2cpu-4gb` e 30 sementes, com os
dados em `reports/classif-final/planejamento/`. A acurácia observada foi
0,679 (gemma2), 0,650 (qwen2.5) e 0,370 (llama3.2).

| Estratégia | Escolha correta | Perda média | Testes | Economia de testes | Tempo de inferência |
|---|---|---|---|---|---|
| exaustivo | 100% | 0 | 900 | 0% | 8631 s |
| halving | 73% | 0,007 | 140 | 84% | 1502 s |
| racing | 100% | 0 | 653 | 27% | 7313 s |
| agente (5 sementes) | 100% | 0 | 632 | 30% | 7200 s |

Com dados reais, a economia do racing caiu de 55% para 27%. O llama3.2 é
descartado cedo, mas gemma2 e qwen2.5 ficam a 2,9 pontos de distância, dentro
do intervalo de confiança, e o racing testa os dois até o fim. O halving
corta 84% dos testes, mas escolhe o qwen2.5 em 8 de 30 ordens.

O agente (`gemini-3.6-flash`) fez 6 chamadas por execução, com cerca de 8,5 mil
tokens e 56 s de espera. Das 30 chamadas, 4 caíram no fallback para o racing
por erro 503. Nas mesmas 5 sementes, o racing fez 660 testes (7355 s) e o
agente fez 632 (7200 s). Descontado o tempo do agente, o ganho líquido é de
uns 100 s, marginal. Com modelos quase empatados, o racing gratuito é
suficiente.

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

1. Dar ao agente informação que a regra não usa (latência, RAM, teto do perfil) e ver se aí ele supera o racing.
2. Regra de parada por equivalência prática (diferença menor que uma margem → escolher o mais barato) e critério que penalize modelos no teto de RAM.
3. Uma execução ao vivo com o agente decidindo durante o benchmark, para medir o overhead real.
