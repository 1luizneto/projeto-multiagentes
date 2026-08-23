# Quickstart: Matriz Comparativa e Fronteira de Pareto (Dados)

Valida, de ponta a ponta, que a matriz comparativa reflete corretamente as
combinações modelo × perfil de um benchmark e sinaliza a fronteira de Pareto
(US1/US2/US3 do spec.md).

## Pré-requisitos

- Backend rodando localmente (`Backend/`), venv ativado, migrações aplicadas.
- Um `BenchmarkConfig` concluído com pelo menos 2 modelos e 2 perfis de hardware
  (4 combinações), com prompts com gabarito avaliados via `POST .../avaliar/`
  (US-22) para pelo menos algumas das combinações.

## Cenário 1 — Matriz completa com as 4 combinações (US1)

1. `GET /api/v1/benchmarks/benchmarks/{id}/matriz-comparativa/`.
2. **Esperado**: `cells` traz exatamente 4 itens, um por combinação modelo ×
   perfil, cada um com `latency_seconds_median` preenchido (contrato em
   `contracts/matriz-comparativa.md`).

## Cenário 2 — Dominância clara marca só a melhor combinação (US2)

1. Preparar dados onde a combinação A tem latência menor, qualidade maior e RAM
   pico menor do que a combinação B (dominância total nos 3 eixos).
2. Consultar a matriz.
3. **Esperado**: A aparece com `pareto_optimal: true`; B aparece com
   `pareto_optimal: false`.

## Cenário 3 — Benchmark nunca avaliado usa Pareto de 2 eixos (US2/edge case)

1. Um benchmark cujas execuções nunca passaram por `POST .../avaliar/`.
2. Consultar a matriz.
3. **Esperado**: `pareto_axes == ["latencia", "recurso"]`; todas as células com
   dados disponíveis recebem `quality_score_mean: null`, mas ainda assim têm
   `pareto_optimal: true/false` calculado com os 2 eixos restantes.

## Cenário 4 — Célula sem execuções concluídas fica marcada como sem dados (US3)

1. Um benchmark onde todas as execuções de uma combinação específica falharam
   ou tiveram timeout (zero `COMPLETED`).
2. Consultar a matriz.
3. **Esperado**: essa combinação aparece com `status: "sem_dados"`, todos os
   valores de métrica `null`, e `pareto_optimal: null` (fora do cálculo).

## Verificação automatizada equivalente

Os cenários acima são cobertos por testes automatizados:

- `Backend/tests/benchmarks/test_analytics_io.py` — `group_executions_by_model_hardware()`.
- `Backend/tests/benchmarks/test_comparative_matrix_service.py` — matriz completa,
  dominância de Pareto (2 e 3 eixos), status `sem_dados`.
- `Backend/tests/benchmarks/test_api.py` — contrato HTTP da nova ação.

Rodar: `Backend/venv/Scripts/python.exe -m pytest Backend/tests/benchmarks/test_comparative_matrix_service.py Backend/tests/benchmarks/test_analytics_io.py Backend/tests/benchmarks/test_api.py -v`
