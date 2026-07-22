---
description: "Task list for US-11b — Garantir Execução Sequencial e Isolada"
---

# Tasks: Garantir Execução Sequencial e Isolada

**Input**: Design documents from `specs/011b-execucao-sequencial-isolada/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | quickstart.md ✅ (sem contracts/ — não há endpoint novo)

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos distintos, sem dependências incompletas)
- **[Story]**: A qual User Story pertence ([US1], [US2], [US3])

---

## Phase 1: Setup

**Purpose**: Nenhuma setup adicional necessária — apps `execucao_benchmark` e `benchmarks` já existem, arquitetura sequencial já implementada na US-10.

> ✅ Pular direto para Phase 2.

---

## Phase 2: Foundational (Pré-requisito bloqueante)

**Purpose**: Enriquecer os logs de início/fim de container com `container_id` correlacionável — pré-requisito de auditabilidade usado tanto pela US1 quanto pela US2 (as duas citam "logs"/observação de containers no seu Independent Test).

**⚠️ CRÍTICO**: Nenhuma user story desta feature depende de código de produção além deste — mas a validação de US1/US2 fica mais fraca sem isso.

- [ ] T001 Em `Backend/execucao_benchmark/services.py`, método `iniciar_servico_restrito`: logo após `container.reload()` (container criado com sucesso), adicionar `logger.info("Container restrito iniciado", extra={"container_id": container.id, "hardware_profile": getattr(perfil, "nome", None)})` — usa `getattr` porque `HardwareSimples` (dataclass) não tem campo `nome` hoje; se não existir, loga só `container_id` (não é bloqueante criar o campo agora, ver Assumptions do spec)
- [ ] T002 No mesmo método, no bloco `finally` (log de encerramento já existente `"Container de serviço restrito finalizado"`): adicionar `container_id` ao `extra` do log, usando o `container.id` capturado antes da tentativa de remoção (guardar em variável local antes do `try` de limpeza, já que após `container.remove()` o objeto pode não ter mais o id acessível de forma confiável)
- [ ] T003 [P] Em `Backend/execucao_benchmark/tests.py`: `test_iniciar_servico_restrito_loga_container_id_no_inicio_e_fim` — mockar `docker.from_env`, capturar as chamadas ao logger (via `caplog` do pytest ou mock de `logger.info`), e assertar que tanto o log de início quanto o de fim contêm o mesmo `container_id` do container mockado

**Checkpoint**: Logs de início/fim de container correlacionáveis por `container_id` — pode prosseguir com as User Stories.

---

## Phase 3: User Story 1 — Garantir Isolamento Total Entre Execuções (Priority: P1) 🎯 MVP

**Goal**: Provar, com teste automatizado, que `execute_all` nunca tem mais de um container de inferência restrito ativo ao mesmo tempo — mesmo com múltiplos perfis, múltiplos modelos e reinício por OOM no meio de um perfil.

**Independent Test**: Rodar um benchmark com 2+ perfis de hardware e 2+ modelos (mockado), e verificar que um contador de "containers ativos" nunca excede 1 durante toda a execução.

### Testes — US1

- [ ] T004 [US1] Em `Backend/tests/benchmarks/test_executor.py` (na classe `TestBenchmarkExecutorHardwareProfiles` ou uma nova classe dedicada): `test_nunca_mais_de_um_container_ativo_simultaneamente` — monta um benchmark com 2 perfis e 2 modelos (reaproveitar padrão de `two_profile_setup`, ajustando pra 2x2); mocka `ExecutorDeContainer.iniciar_servico_restrito` retornando um context manager cujo `__enter__` incrementa um contador compartilhado (`active_containers`) e `__exit__` decrementa; mocka `docker_esta_rodando` e `OllamaService` (test_connection/generate_response) normalmente; chama `executor.execute_all(benchmark)`; assertar, via uma lista de snapshots do contador capturada a cada incremento/decremento, que o valor **nunca** passou de 1
- [ ] T005 [P] [US1] No mesmo arquivo: `test_nunca_mais_de_um_container_ativo_com_reinicio_por_oom` — mesma mecânica de T004, mas com `verificou_oom` retornando `True` na primeira célula de um dos perfis (forçando reinício de container no meio do perfil, como em `test_oom_failure_has_no_retry_and_restarts_container` já existente); assertar que o contador de containers ativos ainda assim nunca excede 1, mesmo durante o reinício

**Checkpoint**: Garantia de isolamento (nunca >1 container ativo) provada por teste, inclusive no caso de reinício por OOM. Rodar `pytest tests/benchmarks/test_executor.py -v`.

---

## Phase 4: User Story 2 — Garantir Liberação de Recursos Antes da Próxima Célula (Priority: P1)

**Goal**: Provar que uma célula só é processada depois que a anterior foi totalmente concluída (resultado + métricas persistidos), e que a troca de perfil só cria o próximo container depois que o anterior foi efetivamente encerrado.

**Independent Test**: Inspecionar, num teste com mocks instrumentados, a ordem exata de chamadas (persistência de `Execution` e teardown/setup de container) e confirmar que segue estritamente `processa célula → persiste resultado → (se última célula do perfil) encerra container → cria próximo container`, sem intercalação.

### Testes — US2

- [ ] T006 [US2] Em `test_executor.py`: `test_celula_so_comeca_apos_persistencia_da_celula_anterior` — mocka `Execution.objects.filter(...).update(...)` (ou observa diretamente via `db` real de teste) pra registrar, numa lista ordenada, cada `(exec_id, timestamp_ou_ordem)` no momento da persistência; mocka o processamento de célula (`_process_task` ou o cliente Ollama) pra também registrar quando cada célula *começa* a ser processada; assertar que, pra toda célula N > 1, o registro de "começo do processamento" da célula N vem estritamente depois do registro de "persistência concluída" da célula N-1
- [ ] T007 [P] [US2] Em `test_executor.py`: `test_container_do_perfil_anterior_encerra_antes_do_proximo_iniciar` — reaproveita a mecânica de contador/mock de T004, mas com asserção mais específica: para benchmarks com 2+ perfis, o `__exit__` do container do perfil A é registrado (numa lista de eventos ordenada) estritamente antes do `__enter__` do container do perfil B, nunca havendo uma célula do perfil B processada com o container do perfil A ainda "aberto" no mock

**Checkpoint**: Garantia de que troca de perfil libera recursos antes de avançar, e que células não se sobrepõem em processamento. Rodar `pytest tests/benchmarks/test_executor.py -v`.

---

## Phase 5: User Story 3 — Avisar Sobre Processos Pesados do Host Durante a Coleta (Priority: P2)

**Goal**: Adicionar um aviso visível na documentação de uso, recomendando fechar processos pesados do host antes de coletar métricas.

**Independent Test**: Conferir que `specs/010-iniciar-execucao-benchmark/quickstart.md` contém o aviso na seção de Pré-requisitos, antes das instruções de execução.

### Implementação — US3

- [ ] T008 [US3] Em `specs/010-iniciar-execucao-benchmark/quickstart.md`, seção "Pré-requisitos": adicionar um item de aviso, ex.: "⚠️ Feche processos pesados do host (outros containers, builds, jogos, etc.) antes de iniciar a coleta de métricas — CPU/RAM concorrentes fora do benchmark contaminam as medições de consumo de recursos (US-15) e de tempo de resposta."

**Checkpoint**: Aviso presente e visível no único quickstart de execução do projeto.

---

## Phase Final: Polish & Cross-Cutting Concerns

- [ ] T009 Rodar a suíte completa: `cd Backend && .\.venv\Scripts\pytest tests/ execucao_benchmark/tests.py ollama_metrics/tests.py -m "not integration"` — todos os testes (existentes + novos desta US) devem passar sem regressões
- [ ] T010 [P] Validar manualmente os cenários 1–3 de `specs/011b-execucao-sequencial-isolada/quickstart.md` com uma execução real (Docker + Ollama rodando) — confirmar via `docker ps` ao vivo e via logs que não há sobreposição, complementando a garantia já provada pelos testes automatizados
- [ ] T011 [P] Validar o cenário 4 do mesmo quickstart (conferir que o aviso da T008 está visível)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 2 (Foundational)**: Começa imediatamente — sem pré-requisitos. Não bloqueia tecnicamente as demais fases (US1/US2 não dependem do log pra funcionar), mas deve vir antes por ser pré-requisito de auditabilidade citado no Independent Test de ambas.
- **Phase 3 (US1)** e **Phase 4 (US2)**: Podem ser feitas em qualquer ordem entre si, ou em paralelo (arquivos de teste distintos dentro do mesmo `test_executor.py`, mas funções de teste independentes)
- **Phase 5 (US3)**: Totalmente independente das demais — só depende de `specs/010-iniciar-execucao-benchmark/quickstart.md` existir (já existe)
- **Phase Final**: Depende de todas as fases anteriores

### Dependências dentro de cada fase

```
T001 → T002 (mesmo método, T002 depende do container_id capturado em T001 estar disponível no finally)
T001, T002 → T003 (implementação pronta → teste)
T004 → T005 (T005 reaproveita a mecânica de contador criada em T004)
T006, T007 são independentes entre si (mecanismos de asserção diferentes)
T008 é isolado (só documentação)
```

### Oportunidades de Paralelismo

- T003 pode ser escrito em paralelo com o início de T004/T006 (arquivos diferentes: `execucao_benchmark/tests.py` vs `tests/benchmarks/test_executor.py`)
- T005 e T007 podem rodar em paralelo entre si (funções de teste independentes no mesmo arquivo, sem dependência uma da outra)
- T008 pode ser feito a qualquer momento, em paralelo com qualquer outra fase
- T010 e T011 são validações manuais independentes, podem ser feitas em paralelo por pessoas diferentes se necessário

---

## Parallel Example: User Story 1 + User Story 2

```
Paralelo A: T004 — nunca mais de 1 container ativo (caso normal)
Paralelo B: T006 — célula só começa após persistência da anterior
(depois de T004 pronto)
Paralelo C: T005 — mesma garantia da T004, com reinício por OOM
Paralelo D: T007 — encerramento do perfil anterior antes do próximo iniciar
```

---

## Implementation Strategy

### MVP (User Story 1 apenas)

1. Completar Phase 2: T001 → T002 → T003 (logs auditáveis são pré-requisito de contexto, mesmo não bloqueando tecnicamente)
2. Completar Phase 3: T004 → T005
3. **PARAR E VALIDAR**: `pytest tests/benchmarks/test_executor.py -v` + cenário 1 do quickstart (`docker ps` ao vivo)
4. Demonstrar que a garantia de isolamento está formalmente provada, não só "seguindo por acaso" da arquitetura da US-10

### Entrega Incremental

1. Phase 2 → logs auditáveis prontos → contexto pra todo o resto
2. Phase 3 → US1 pronta (isolamento total provado) → demo — **MVP aqui**
3. Phase 4 → US2 pronta (liberação de recursos entre células/perfis provada) → demo
4. Phase 5 → US3 pronta (aviso de documentação) → demo
5. Polish → validação manual real + suíte completa → entrega final

---

## Notes

- Esta US é majoritariamente **validação formal** de um comportamento que a US-10 já implementa por decisão de arquitetura (execução estritamente sequencial, sem nenhuma primitiva de concorrência) — não há reescrita do orquestrador, só instrumentação de logging (Phase 2) e testes que prova rigorosamente a garantia (Phases 3-4), mais um aviso de documentação (Phase 5)
- Se no futuro alguém reintroduzir paralelismo em `execute_all` (ex.: reviver as estratégias `PARALLEL_2/4/MAX` que hoje são ignoradas), os testes de T004/T005/T007 devem falhar imediatamente — é a proteção contra regressão que esta US existe para estabelecer
- A decisão de granularidade de container (por célula vs. por perfil, pendente de revisão na US-11) **não é** tocada por nenhuma task aqui — ver Assumptions do `spec.md`
