---
description: "Task list (reconstrução retroativa) for US-11 — Aplicar Restrições de Hardware via Docker"
---

# Tasks: Aplicar Restrições de Hardware via Docker

**Input**: Design documents from `specs/011-restricoes-hardware-docker/`

**Nota**: Esta US foi implementada por Arthur Taveira sem seguir o processo Spec Kit. As tasks abaixo foram reconstruídas retroativamente a partir do código e dos testes já existentes (`Backend/execucao_benchmark/`), a pedido do usuário, para fins de rastreabilidade — todas já estão concluídas.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Adicionar `docker` (SDK Python do Docker) como dependência em `Backend/requirements.txt`

---

## Phase 2: User Story 1 — Simular fielmente o hardware edge de um perfil (Priority: P1)

### Implementação — US1

- [X] T002 [US1] `Backend/execucao_benchmark/services.py`: dataclass `HardwareSimples` (cpu, memoria_mb, permite_swap)
- [X] T003 [US1] `Backend/execucao_benchmark/services.py`: `docker_esta_rodando()` — verifica disponibilidade do daemon via `client.ping()`
- [X] T004 [US1] `Backend/execucao_benchmark/services.py`: `ExecutorDeContainer.__init__` — levanta exceção explícita se Docker não estiver rodando (depende de T003)
- [X] T005 [US1] `Backend/execucao_benchmark/services.py`: `ExecutorDeContainer.rodar_container` — contextmanager, cria container com `nano_cpus`/`mem_limit`/`memswap_limit` derivados de `HardwareSimples` (depende de T002, T004)
- [X] T006 [US1] `Backend/execucao_benchmark/services.py`: `ExecutorDeContainer.iniciar_servico_restrito` — contextmanager de container de longa duração (usado pelo fluxo real de benchmark desde a US-10), mesmos limites de CPU/RAM, + publicação de porta e volumes (depende de T002, T004)
- [X] T007 [US1] `Backend/execucao_benchmark/services.py`: `ExecutorDeContainer.obter_porta_publicada` — retry com backoff fixo (5 tentativas, 0.5s) pra condição de corrida do Docker Desktop na publicação da porta (depende de T006)

### Testes — US1

- [X] T008 [P] [US1] `test_docker_esta_rodando_com_sucesso`
- [X] T009 [P] [US1] `test_criar_container_com_limites_corretos`
- [X] T010 [P] [US1] `test_iniciar_servico_restrito_com_limites_e_porta_publicada`
- [X] T011 [P] [US1] `test_obter_porta_publicada_le_host_port_correto`
- [X] T012 [P] [US1] `test_obter_porta_publicada_sem_porta_levanta_erro`
- [X] T013 [P] [US1] `test_obter_porta_publicada_retenta_ate_porta_aparecer`
- [X] T014 [P] [US1] `test_conversao_cpu_para_nano_cpus` (parametrizado — 0.5/1.0/2.0 vCPUs → nano_cpus correspondentes)

**Checkpoint**: Perfis de hardware aplicados de forma verificável via Docker SDK.

---

## Phase 3: User Story 2 — Detectar quando o limite de memória mata o processo (Priority: P1)

### Implementação — US2

- [X] T015 [US2] `Backend/execucao_benchmark/services.py`: `ExecutorDeContainer.verificou_oom(container)` — lê `container.attrs["State"]["OOMKilled"]` (depende de T004)
- [X] T016 [US2] `Backend/execucao_benchmark/services.py`: `ExecutorDeContainer.esperar_e_coletar` — usado pelo caminho one-shot (`rodar_container`/`executar_tarefa`), retorna `ResultadoExecucao` incluindo `morreu_por_falta_de_memoria` (depende de T015)

### Testes — US2

- [X] T017 [P] [US2] `test_container_morre_por_falta_de_memoria_oom`
- [X] T018 [P] [US2] `test_executar_container_e_coletar_resultado_com_sucesso`
- [X] T019 [P] [US2] `test_coletar_resultado_com_fixture`

**Checkpoint**: OOM detectado de forma confiável via Docker SDK, sem depender de parsing de logs.

---

## Phase 4: User Story 3 — Garantir que nenhum container restrito sobra rodando (Priority: P2)

### Implementação — US3

- [X] T020 [US3] `Backend/execucao_benchmark/services.py`: bloco `finally` em `rodar_container` e `iniciar_servico_restrito` — `stop()` + `remove(force=True)`, com `try/except` best-effort em volta (não propaga erro de limpeza, só loga `warning`) (depende de T005, T006)
- [X] T021 [US3] `Backend/execucao_benchmark/services.py`: logging correlacionável de início/fim de container por `container_id` (US-11b, reforça auditoria de que nunca há sobreposição entre containers restritos) (depende de T006)

### Testes — US3

- [X] T022 [P] [US3] `test_iniciar_servico_restrito_loga_container_id_no_inicio_e_fim` (via `caplog`)

**Checkpoint**: Nenhum container restrito remanescente após qualquer execução, mesmo com erro no meio do caminho.

---

## Phase Final: Polish & Cross-Cutting Concerns

- [X] T023 `executar_tarefa` (função top-level) — combina `ExecutorDeContainer` + `rodar_container` + `esperar_e_coletar` num fluxo one-shot completo; caminho legado, não exercitado pelo fluxo real de benchmark (que usa `iniciar_servico_restrito` desde a US-10)

---

## Notas

- `ExecutionLog` (model) existe no schema desde a migration inicial desta US, mas nenhuma task de código de produção o popula — ver spec.md, Assumptions.
- Todas as 23 tasks acima já estavam concluídas antes desta documentação retroativa ser escrita; nenhuma implementação nova foi feita como parte deste trabalho de documentação.
