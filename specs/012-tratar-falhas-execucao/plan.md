# Implementation Plan: Tratar Falhas Durante a Execução

**Branch**: `feature-US12-Tratar_Falhas_Durante_a_Execucao` | **Date**: 2026-07-29 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/012-tratar-falhas-execucao/spec.md`

## Summary

Fecha os três gaps identificados entre o código atual de `benchmarks.services.benchmark_executor.BenchmarkExecutor` (Jeferson/Arthur, sem SDD) e os critérios de aceite da US-12: (1) uma chamada de inferência que trava hoje bloqueia o benchmark inteiro, pois nenhuma chamada ao Ollama tem limite de tempo — passa a existir um timeout fixo de 120s (via `httpx`, usado internamente pelo client `ollama`), reaproveitando o padrão já existente de reinício de container por OOM (`_run_profile_cells`) também para o caso de timeout; (2) uma célula pulada por incompatibilidade (multimodal em modelo texto) hoje é registrada como `COMPLETED`, inflando artificialmente a taxa de sucesso — passa a usar um novo status `SKIPPED`; (3) `get_progress`/`generate_results` passam a expor contagens separadas de bem-sucedidas/puladas/falhadas. OOM (já tratado) e falha de carregamento de modelo (já cai no catch genérico) ganham mensagens de motivo estruturadas e consistentes, seguindo o padrão de tag que já existe para OOM (`"(OOM)"` no campo `error`).

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack das US-10/US-11b)

**Primary Dependencies**: `httpx` 0.28.1 — já instalado como dependência transitiva do client `ollama` (o `ollama.Client` internamente cria um `httpx.Client` e repassa `timeout`/demais kwargs); esta US passa a importar `httpx` diretamente em `benchmark_executor.py` para capturar `httpx.TimeoutException`, então `httpx==0.28.1` precisa ser adicionado explicitamente a `Backend/requirements.txt` (hoje só transitivo). Nenhuma outra dependência nova.

**Storage**: SQLite (dev) — 1 migration nova em `benchmarks`: adiciona `SKIPPED` às choices de `Execution.status` (`ExecutionStatus`). Sem alteração de schema/colunas.

**Testing**: pytest + pytest-django — testes novos/estendidos em `Backend/tests/benchmarks/test_executor.py`: timeout sem retry + reinício de container (espelhando `test_oom_failure_has_no_retry_and_restarts_container`), status `SKIPPED` no lugar de `COMPLETED` para célula pulável, contagens separadas em `get_progress`, mensagens de motivo estruturadas para OOM/timeout/falha-de-modelo/erro genérico.

**Target Platform**: Backend Django local; mesma dependência de Docker já existente desde US-10/US-11/US-11b.

**Project Type**: Web service REST (backend Django) — sem endpoint novo; `get_progress`/`generate_results` (já expostos via `BenchmarkViewSet`) ganham uma chave adicional (`skipped`) no payload existente — mudança aditiva, não quebra contrato.

**Performance Goals**: N/A explícito — timeout de 120s por chamada de inferência é uma cota de segurança, não uma meta de throughput.

**Constraints**: Timeout fixo de 120s, não configurável nesta US (US-13, mesmo sprint, introduz a configuração pelo usuário — ver spec.md, Assumptions). Uma célula que falha por timeout MUST NOT ser reexecutada automaticamente. Após um timeout, o container restrito do perfil MUST ser recriado antes da próxima célula, mesmo que force a próxima célula a ser cold start novamente (aceito, ver spec.md Clarifications).

**Scale/Scope**: Mudança concentrada em 3 arquivos de produção (`execution.py`, `ollama_service.py`, `benchmark_executor.py`) + 1 migration + testes. Nenhum app novo, nenhum endpoint novo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa nova; timeout é um limite sobre a chamada local já existente ao Ollama restrito |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Testes novos obrigatórios para timeout sem retry, reinício de container, status `SKIPPED`, contagens de `get_progress` e mensagens de motivo por categoria |
| III. Logging Estruturado | ✅ PASS | Timeout e skip passam a gerar `logger.warning`/`logger.info` estruturado, seguindo o padrão já existente para OOM em `_run_profile_cells` |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS | Reforça a garantia de isolamento entre células — uma chamada travada não pode deixar resíduo de estado para a célula seguinte no mesmo container |
| V. Separação Backend/Frontend | ✅ PASS | Sem mudança de frontend; mudança de payload é aditiva (nova chave `skipped`), não quebra consumidores existentes do contrato de `get_progress`/`generate_results` |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Nenhuma abstração nova — reaproveita o mecanismo de reinício de container já existente para OOM (agora também aciona para timeout) e o status `TIMEOUT` que já existia no enum mas nunca era atribuído |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/012-tratar-falhas-execucao/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
└── tasks.md             ← /speckit-tasks (ainda não criado)
```

Sem `contracts/` nesta US — nenhum endpoint novo nem mudança de contrato de API; o payload de `get_progress`/`generate_results` ganha uma chave aditiva, já documentada no `data-model.md` desta feature.

### Source Code (repository root)

```text
Backend/
├── requirements.txt                     # + httpx==0.28.1 (import direto para capturar httpx.TimeoutException)
├── benchmarks/
│   ├── models/
│   │   └── execution.py                 # ExecutionStatus: + SKIPPED = "SKIPPED", "Pulada"
│   ├── migrations/
│   │   └── 000X_execution_status_skipped.py   # nova migration (apenas metadado de choices)
│   └── services/
│       ├── ollama_service.py            # OllamaService.__init__: + parâmetro timeout: float | None, repassado ao ollama.Client(host=..., timeout=...)
│       └── benchmark_executor.py        # + INFERENCE_TIMEOUT_SECONDS = 120 (constante de módulo)
│                                         # _run_profile_cells: OllamaService instanciado com timeout=INFERENCE_TIMEOUT_SECONDS;
│                                         #   passa a tratar TIMEOUT igual a OOM no gatilho de reinício de container (break do loop interno)
│                                         # _process_task: captura httpx.TimeoutException antes do catch genérico -> status TIMEOUT, sem retry,
│                                         #   motivo estruturado ("Timeout: sem resposta em {N}s"); branch de skip multimodal -> status SKIPPED;
│                                         #   motivo de OOM e de falha de carregamento de modelo (ResponseError "model not found"/"not found") passam a
│                                         #   usar prefixos consistentes e parseáveis, mantendo compatibilidade com a checagem "(OOM)" já usada em execute_all
│                                         # get_progress: + contagem "skipped"; "failed" passa a agregar status FAILED e TIMEOUT
│
Backend/tests/
└── benchmarks/
    └── test_executor.py                 # + teste de timeout sem retry + reinício de container (espelha test_oom_failure_has_no_retry_and_restarts_container)
                                          # + teste de status SKIPPED (ajusta test_multimodal_soft_skip_for_text_model)
                                          # + teste de get_progress com célula pulada e com timeout (estende test_get_progress_reflects_matrix_with_profiles)
                                          # + teste de motivo estruturado para falha de carregamento de modelo (model not found no client mock)
```

**Structure Decision**: Todo o trabalho fica dentro do app `benchmarks` já existente, reaproveitando `BenchmarkExecutor`, `OllamaService` e o enum `ExecutionStatus` (que já continha `TIMEOUT`, nunca atribuído). Nenhum app novo, nenhuma entidade nova, nenhuma migration de schema (apenas metadado de choices). O único arquivo fora de `benchmarks` tocado é `requirements.txt`, para declarar `httpx` como dependência direta (hoje só transitiva via `ollama`).

## Complexity Tracking

> Sem violações na Constitution Check — seção não aplicável.
