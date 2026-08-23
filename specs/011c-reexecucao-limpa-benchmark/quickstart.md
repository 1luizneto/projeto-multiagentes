# Quickstart: Reexecução Limpa de Benchmark

Valida, de ponta a ponta, que reexecutar um benchmark já concluído cria uma
rodada nova sem apagar a anterior, e que resultados/matriz/comparação/
avaliação/exportação/progresso passam a considerar só a rodada atual (US1/US2
do spec.md).

## Pré-requisitos

- Backend rodando localmente (`Backend/`), venv ativado, **migração desta
  feature aplicada** (`python manage.py migrate`).
- Um `BenchmarkConfig` com pelo menos 1 modelo, 1 perfil de hardware e 1 prompt
  com gabarito, já executado até a conclusão (`POST .../executar/` uma vez, `GET
  .../progresso/` até `percentage: 100.0`).

## Cenário 1 — Reexecutar cria rodada nova, sem duplicar nem perder dado (US1)

1. Anotar `GET .../resultados/` da rodada 1 (contagens, latências).
2. `POST .../executar/` de novo (sem alterar a configuração).
3. Esperar a conclusão (`GET .../progresso/` até `100.0`).
4. `GET .../resultados/` de novo.
5. **Esperado**: os números batem com uma execução "do zero" (mesma contagem
   por célula que a rodada 1 teve, não o dobro) — e, verificando o banco
   diretamente, as execuções da rodada 1 continuam lá (não foram apagadas),
   só com `run_number` diferente das novas.

## Cenário 2 — Retomar execução interrompida não cria rodada nova (US2)

1. Iniciar a execução de um benchmark e interrompê-la no meio (ex.: `POST
   .../pausar/`, se existir, ou interromper o processo).
2. `POST .../executar/` de novo pra retomar.
3. **Esperado**: as execuções já `COMPLETED` antes da interrupção continuam
   com o mesmo `run_number` de antes — nenhuma rodada nova foi criada, a
   execução só continua processando as células `PENDING` restantes.

## Cenário 3 — Avaliação de qualidade não mistura rodadas (US1, FR-008)

1. Executar um benchmark, avaliar sua qualidade (`POST .../avaliar/`).
2. Reexecutar o benchmark (nova rodada) e deixá-lo concluir.
3. `POST .../avaliar/` de novo.
4. **Esperado**: a resposta classifica só as execuções da rodada nova como
   elegíveis/avaliadas — nenhuma execução da rodada 1 aparece nas listas.

## Cenário 4 — Matriz comparativa e comparação entre benchmarks (US1)

1. Reexecutar um benchmark já usado numa matriz comparativa (US-20c) ou numa
   comparação com outro benchmark (US-21).
2. Consultar `.../matriz-comparativa/` e `.../comparar/` de novo.
3. **Esperado**: os números refletem só a rodada mais recente — nenhuma
   mistura com a rodada anterior.

## Verificação automatizada equivalente

- `Backend/tests/benchmarks/test_model.py` — `current_run_executions`.
- `Backend/tests/benchmarks/test_executor.py` — reexecução incrementa
  `run_number`/não incrementa em resume/`get_progress()` por rodada.
- `Backend/tests/benchmarks/test_comparative_matrix_service.py`,
  `test_quality_judge_service.py`, `test_results_export_service.py`,
  `test_benchmark_comparison_service.py` — cada um com um teste confirmando
  que rodadas anteriores são ignoradas.

Rodar: `Backend/venv/Scripts/python.exe -m pytest Backend/tests/benchmarks -v -k "run_number or current_run or reexec"`
