---
description: "Task list for US-12 — Tratar Falhas Durante a Execução"
---

# Tasks: Tratar Falhas Durante a Execução

**Input**: Design documents from `specs/012-tratar-falhas-execucao/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | quickstart.md ✅ (sem contracts/ — não há endpoint novo)

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos distintos, ou mesma arquivo/funções não sobrepostas, sem dependências incompletas)
- **[Story]**: A qual User Story pertence ([US1], [US2], [US3])

---

## Phase 1: Setup

**Purpose**: Declarar `httpx` como dependência direta — hoje só está presente como dependência transitiva do pacote `ollama`, e o US1 passa a importá-lo diretamente para capturar `httpx.TimeoutException` (ver research.md, Decisão 6).

- [X] T001 Em `Backend/requirements.txt`, adicionar a linha `httpx==0.28.1` (versão já instalada no `.venv`, confirmada via `Backend/.venv/Lib/site-packages`)

---

## Phase 2: Foundational

**Purpose**: Nenhuma tarefa bloqueante compartilhada entre as três user stories — cada uma toca uma combinação distinta de `_process_task`/`get_progress`/`ExecutionStatus`, sem pré-requisito comum além do Setup (T001, necessário só para US1).

> ✅ Pular direto para Phase 3.

---

## Phase 3: User Story 1 — Um modelo travado não trava a bateria inteira (Priority: P1) 🎯 MVP

**Goal**: Uma chamada de inferência que trava é detectada em até 120s, marcada como `TIMEOUT` sem retentativa automática, e o container restrito do perfil é recriado antes da próxima célula — sem interromper as demais células/perfis. Cobre também a garantia mais geral de FR-003 (qualquer falha de célula, incluindo falha de infraestrutura do perfil inteiro, não trava o benchmark).

**Independent Test**: Rodar um benchmark com 2 células no mesmo perfil onde a primeira chamada ao Ollama nunca retorna (mock de `httpx.TimeoutException`); verificar que a célula 1 fica `TIMEOUT`, sem retry, o container é recriado (2 chamadas a `iniciar_servico_restrito`), e a célula 2 é processada normalmente.

### Implementação — US1

- [X] T002 [US1] Em `Backend/benchmarks/services/benchmark_executor.py`: adicionar `import httpx` e a constante de módulo `INFERENCE_TIMEOUT_SECONDS = 120` (próximo de `ExecutionStrategy`), conforme FR-001/Clarifications do spec.md (valor fixo, não configurável nesta US; aplica-se ao caminho de `_run_profile_cells`, não ao método legado `execute_next` — ver Assumptions do spec.md)
- [X] T003 [P] [US1] Em `Backend/benchmarks/services/ollama_service.py`, `OllamaService.__init__`: adicionar parâmetro `timeout: float | None = None`; quando `host` é fornecido, repassar `Client(host=host, timeout=timeout)` (quando `host` é `None`, comportamento inalterado — client global sem timeout, fora do escopo desta US, ver plan.md Structure Decision)
- [X] T004 [US1] Em `_run_profile_cells` (`benchmark_executor.py`), na construção de `svc = OllamaService(...)`: passar `timeout=INFERENCE_TIMEOUT_SECONDS` (depende de T002, T003)
- [X] T005 [P] [US1] Em `Backend/tests/benchmarks/test_executor.py`, `test_ollama_service_targets_profile_container_port`: atualizar a asserção `mock_ollama_class.assert_any_call(host="http://localhost:32768")` para `mock_ollama_class.assert_any_call(host="http://localhost:32768", timeout=INFERENCE_TIMEOUT_SECONDS)` — este teste existente quebra assim que T004 for aplicado, pois passa a checar os kwargs exatos da chamada (depende de T004; importar `INFERENCE_TIMEOUT_SECONDS` de `benchmarks.services.benchmark_executor` no topo do arquivo de teste)
- [X] T006 [US1] Em `_process_task` (`benchmark_executor.py`): manter um único bloco `except Exception as e:` (não criar um `except httpx.TimeoutException` separado — isso executaria antes da checagem de `oom_check()` e quebraria a prioridade do diagnóstico de OOM quando ambos coincidem). Dentro do bloco existente, na ordem: (1) `if oom_check is not None and oom_check():` — inalterado; (2) `elif isinstance(e, httpx.TimeoutException):` — **novo** — retornar imediatamente `status=ExecutionStatus.TIMEOUT`, `error=f"Timeout: modelo não respondeu em {INFERENCE_TIMEOUT_SECONDS}s."`, **sem** entrar no fluxo de retry (FR-002); (3) fallback para a lógica de retry/`max_retries` já existente (depende de T002)
- [X] T007 [US1] Em `_run_profile_cells`, no bloco que hoje detecta `"(OOM)" in (result_data.get("error") or "")` e dá `break` no loop interno pra forçar reinício de container: estender a condição para também disparar quando `result_data.get("status") == ExecutionStatus.TIMEOUT` (reaproveita o mesmo mecanismo de restart já usado para OOM — FR-007). **Importante (Constitution III — logging estruturado)**: o `logger.warning` desse bloco hoje tem a mensagem fixa `"Container do perfil morreu por OOM; reiniciando..."` — como o mesmo bloco passa a cobrir dois motivos distintos de restart, a mensagem deve deixar de presumir OOM; usar algo como `f"Container do perfil reiniciado após falha ({result_data.get('status')}); reiniciando para as células restantes."`, mantendo `hardware_profile_id`/`execution_id` no `extra` como já é feito hoje, para que o log continue distinguindo auditável e corretamente OOM de timeout (depende de T006)
- [X] T008 [US1] Em `get_progress` (`benchmark_executor.py`): incluir `ExecutionStatus.TIMEOUT` na contagem de `failed` (ex.: `failed = benchmark.executions.filter(status__in=[ExecutionStatus.FAILED, ExecutionStatus.TIMEOUT]).count()`); conferir que o cálculo de `processed`/`percentage` continua consistente (depende de T006)

### Testes — US1

- [X] T009 [P] [US1] Em `test_executor.py`: `test_timeout_failure_has_no_retry_and_restarts_container` — espelha `test_oom_failure_has_no_retry_and_restarts_container` (mesmo padrão de mocks de `iniciar_servico_restrito`/`obter_porta_publicada`); configurar `mock_executor_instance.verificou_oom.return_value = False` explicitamente (⚠️ por padrão um `MagicMock()` não configurado é truthy, o que mascararia o caminho de timeout com o de OOM); `mock_ollama_instance.generate_response.side_effect = [httpx.ReadTimeout("timed out"), {"response": "ok", "eval_count": 7}]`; assertar 1 célula `TIMEOUT` e 1 `COMPLETED`, `generate_response.call_count == 2` (sem retry na célula travada) e `iniciar_servico_restrito.call_count == 2` (container recriado) (depende de T004, T006, T007)
- [X] T010 [P] [US1] Em `test_executor.py`: novo teste (ou extensão de `test_get_progress_reflects_matrix_with_profiles`) `test_get_progress_conta_timeout_como_falha` — cria execuções com `status=ExecutionStatus.TIMEOUT` diretamente via ORM, chama `executor.get_progress(benchmark)`, assertar que a contagem `failed` inclui essas células (depende de T008)
- [X] T011 [P] [US1] Em `test_executor.py`: `test_falha_de_infraestrutura_do_perfil_nao_trava_execucao` — regressão para o Edge Case "container restrito trava/some no meio do processamento" do spec.md: usando `two_profile_setup`, mockar `ExecutorDeContainer.iniciar_servico_restrito` (ou `obter_porta_publicada`) pra lançar uma exceção genérica de infraestrutura (ex.: `RuntimeError("Container Ollama restrito não ficou pronto a tempo")`) apenas na criação do container do primeiro perfil; assertar que as células pendentes desse perfil ficam `FAILED` com o motivo de falha de infraestrutura já existente em `execute_all` (mensagem `"Falha de infraestrutura no perfil"`), e que o segundo perfil ainda assim é processado normalmente até `COMPLETED`. Este caminho (`execute_all`, linhas do `try/except` em torno de `_run_profile_cells`) já existe no código antes desta US, mas não tinha cobertura de teste — sem dependência de outras tasks desta lista

**Checkpoint**: `cd Backend && .\.venv\Scripts\pytest tests/benchmarks/test_executor.py -v` — timeout tratado como categoria de falha própria, sem travar o benchmark, container recriado; falha de infraestrutura por perfil continua isolada do restante da execução. MVP entregável aqui.

---

## Phase 4: User Story 2 — Distinguir bem-sucedidas, puladas e falhadas no relatório final (Priority: P2)

**Goal**: Uma célula pulada por incompatibilidade (multimodal em modelo texto) passa a ter status próprio `SKIPPED`, e `get_progress` expõe uma contagem separada — deixando de inflar a taxa de sucesso.

**Independent Test**: Rodar um benchmark com uma célula pulável, uma bem-sucedida e uma falhada; consultar `get_progress` e conferir que `completed`, `skipped` e `failed` aparecem como contagens distintas, e que a célula pulada não conta como `completed`.

### Implementação — US2

- [X] T012 [US2] Em `Backend/benchmarks/models/execution.py`, `ExecutionStatus`: adicionar `SKIPPED = "SKIPPED", "Pulada"` às choices
- [X] T013 [US2] Gerar a migration com `cd Backend && python manage.py makemigrations benchmarks`; revisar o arquivo gerado em `Backend/benchmarks/migrations/` e confirmar que altera apenas o metadado de `choices` do campo `status` (sem `AddField`/alteração de coluna) (depende de T012)
- [X] T014 [US2] Em `_process_task` (`benchmark_executor.py`), branch de skip multimodal (`task["is_multimodal"] and task["model_type"] == ModelType.TEXT and task["can_be_skipped"]`): trocar `status=ExecutionStatus.COMPLETED` por `status=ExecutionStatus.SKIPPED`; manter `generated_response`/`metrics` como estão (depende de T012)
- [X] T015 [US2] Em `get_progress` (`benchmark_executor.py`): adicionar `skipped = benchmark.executions.filter(status=ExecutionStatus.SKIPPED).count()` ao dict retornado; incluir `skipped` no cálculo de `processed` (junto de `completed + failed + cancelled`) usado para `percentage` (depende de T012 e de **T008**, já que edita a mesma função de `get_progress` alterada na Phase 3 — aplicar depois de T008, não em paralelo)

### Testes — US2

- [X] T016 [P] [US2] Em `test_executor.py`, `test_multimodal_soft_skip_for_text_model`: atualizar as asserções do loop `for skipped in skipped_executions` — trocar `assert skipped.status == ExecutionStatus.COMPLETED` por `assert skipped.status == ExecutionStatus.SKIPPED` (demais asserções, como o texto `"[SKIPPED]"` na resposta, permanecem) (depende de T014)
- [X] T017 [P] [US2] Em `test_executor.py`: novo teste (ou extensão de `test_get_progress_reflects_matrix_with_profiles`) `test_get_progress_conta_pulada_separado_de_completa` — dois casos no mesmo teste: (1) benchmark misto (padrão de `test_multimodal_soft_skip_for_text_model`, com célula pulável + célula normal), assertar que `get_progress()["skipped"] >= 1` e que essas células não estão em `completed`; (2) benchmark contendo **exclusivamente** células puláveis (Edge Case do spec.md — todo o prompt é multimodal e o único modelo é texto), assertar `skipped == total_executions` e `completed == failed == 0`, sem erro (depende de T015)

**Checkpoint**: `pytest tests/benchmarks/test_executor.py -v` — célula pulada não infla mais a taxa de sucesso; relatório final distingue as 3 categorias exigidas pelo critério de aceite da US-12, inclusive no caso limite de um benchmark 100% pulável.

---

## Phase 5: User Story 3 — Motivo da falha identifica a categoria (Priority: P3)

**Goal**: Uma falha de carregamento de modelo (modelo ausente/corrompido no container restrito) é reportada com um motivo que a distingue claramente de um erro de inferência genérico. OOM e timeout já ficam cobertos pelas fases anteriores (tag `"(OOM)"` já existente; status `TIMEOUT` dedicado da Phase 3).

**Independent Test**: Mockar o client Ollama lançando `ollama.ResponseError("model 'x' not found", status_code=404)` em todas as tentativas de uma célula; verificar que o `error` final contém um prefixo que identifica falha de carregamento de modelo, distinto da mensagem genérica de `test_exponential_backoff_and_failure`.

### Implementação — US3

- [X] T018 [US3] Em `benchmark_executor.py`: adicionar `from ollama import ResponseError` no topo; no branch `if attempt == max_retries:` de `_process_task` (mensagem final de falha após esgotar retentativas), checar `isinstance(e, ResponseError) and e.status_code == 404` → compor a mensagem como `f"Falha ao carregar modelo '{task['model_name']}' no container restrito: {e}"` em vez do texto genérico `"Falha de inferência após {max_retries} retentativas: {e}"`; para qualquer outra exceção, manter o texto genérico inalterado (depende de T006 — reaproveita a mesma estrutura de try/except)

### Testes — US3

- [X] T019 [P] [US3] Em `test_executor.py`: novo teste `test_model_load_failure_reason_e_distinguivel` — `mock_client.generate.side_effect = ResponseError("model 'inexistente' not found", status_code=404)` (repetido para as 4 tentativas via `side_effect=[...]*4` ou instância reutilizável); assertar `status == ExecutionStatus.FAILED` e `"Falha ao carregar modelo" in error`, distinto de `"Falha de inferência após 3 retentativas"` (depende de T018)

**Checkpoint**: `pytest tests/benchmarks/test_executor.py -v` — as 3 categorias de falha do critério de aceite (OOM, timeout, modelo que não carrega) têm motivo identificável sem ler stack trace; `test_exponential_backoff_and_failure` (erro genérico) continua passando sem alteração, confirmando que a mensagem genérica não regrediu.

---

## Phase Final: Polish & Cross-Cutting Concerns

- [ ] T020 Rodar a suíte completa: `cd Backend && .\.venv\Scripts\pytest tests/ execucao_benchmark/tests.py ollama_metrics/tests.py -m "not integration"` — todos os testes (existentes + novos desta US) devem passar sem regressões
- [ ] T021 [P] Validar manualmente os cenários 1–3 de `specs/012-tratar-falhas-execucao/quickstart.md` (status `SKIPPED`, contagem `skipped` em `/progresso/`, motivo estruturado em células `FAILED`) contra um servidor Django real com Docker + Ollama ativos
- [ ] T022 [P] Validar o cenário 4 do mesmo quickstart (timeout forçado com constante reduzida temporariamente) — reverter `INFERENCE_TIMEOUT_SECONDS` para 120 antes de finalizar

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: Sem pré-requisitos — necessária apenas para US1 (T002 importa `httpx`).
- **Phase 2 (Foundational)**: Vazia — nenhuma tarefa bloqueante compartilhada.
- **Phase 3 (US1)**: Depende de T001 (Setup). É o MVP.
- **Phase 4 (US2)**: Independente de US1 em termos de valor de negócio, mas T015 edita a mesma função (`get_progress`) já tocada por T008 (US1) — por isso a ordem sequencial das fases (P1 → P2 → P3) evita conflito de edição, mesmo não havendo dependência lógica forte.
- **Phase 5 (US3)**: T018 reaproveita a estrutura de `_process_task` já modificada por T006 (US1) — sequencial por conveniência de código, não por bloqueio de valor.
- **Phase Final**: Depende de todas as fases anteriores.

### Dependências dentro de cada fase

```
T001 → T002 (constante usa httpx, que precisa estar declarado)
T002, T003 → T004 (constante + parâmetro de timeout → uso em _run_profile_cells)
T004 → T005 (implementação muda a chamada → teste existente precisa acompanhar)
T002 → T006 (import de httpx necessário pro catch)
T006 → T007 (status TIMEOUT precisa existir antes de disparar o restart)
T006 → T008 (status TIMEOUT precisa existir antes de ser contado)
T004, T006, T007 → T009 (teste de integração da US1 depende de toda a implementação)
T008 → T010
(T011 é independente — regressão de código pré-existente, sem dependência de outra task desta lista)

T012 → T013 (model → migration)
T012 → T014, T015
T008 → T015 (mesma função get_progress editada nas duas fases — T015 deve vir depois de T008)
T014 → T016
T015 → T017

T006 → T018 (reaproveita estrutura de _process_task)
T018 → T019
```

### Oportunidades de Paralelismo

- T003 pode ser feito em paralelo com T002 (arquivos diferentes: `ollama_service.py` vs `benchmark_executor.py`)
- T009, T010 e T011 podem ser escritos em paralelo (funções de teste independentes)
- T016 e T017 podem ser escritos em paralelo entre si
- T021 e T022 são validações manuais independentes

---

## Parallel Example: User Story 1

```
Paralelo A: T002 — constante INFERENCE_TIMEOUT_SECONDS + import httpx
Paralelo B: T003 — OllamaService ganha parâmetro timeout
(depois de A + B prontos)
T004 — liga os dois em _run_profile_cells
T005 — corrige teste existente que quebrou
```

---

## Implementation Strategy

### MVP (User Story 1 apenas)

1. Completar Phase 1: T001
2. Completar Phase 3: T002 → T003 → T004 → T005 → T006 → T007 → T008 → T009/T010/T011
3. **PARAR E VALIDAR**: `pytest tests/benchmarks/test_executor.py -v` — confirmar que uma célula travada não trava mais o benchmark inteiro (o problema central que a US-12 existe para resolver)

### Entrega Incremental

1. Phase 1 → dependência declarada
2. Phase 3 → US1 pronta (timeout tratado, sem travar a bateria) → demo — **MVP aqui**
3. Phase 4 → US2 pronta (relatório distingue puladas de bem-sucedidas)
4. Phase 5 → US3 pronta (motivo de falha de modelo é claro)
5. Polish → suíte completa + validação manual

---

## Notes

- OOM já estava tratado antes desta US (`"(OOM)" in error`, testado em `test_oom_failure_has_no_retry_and_restarts_container`) — nenhuma task desta lista reimplementa isso; a Phase 5 só cobre a lacuna real restante (falha de carregamento de modelo).
- `AnalyticsService.calculate_statistics` não precisa de nenhuma mudança (já filtra por `status=="COMPLETED"`) — ver research.md, Decisão 5. Não há task pra isso porque não há código a alterar.
- A US-13 ("Configurar timeout por execução", mesmo sprint) é quem tornará `INFERENCE_TIMEOUT_SECONDS` configurável pelo usuário — esta US entrega um valor fixo (120s) de propósito, conforme Assumptions do spec.md.
- FR-001 (timeout) aplica-se ao caminho real de execução (`execute_all`/`_run_profile_cells`) — o método legado `execute_next` (client global, sem perfil) não é tocado por nenhuma task, por não ser exercitado por nenhum fluxo do sistema hoje (ver Assumptions do spec.md).
