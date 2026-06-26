# Tasks: Validação de Perfil contra Hardware Real

**Input**: Design documents from `specs/004-validar-perfil-hardware/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Constituição**: Princípio II exige TDD — testes incluídos e obrigatórios.

**Organization**: Tarefas agrupadas por user story para implementação e testes independentes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências incompletas)
- **[Story]**: User story à qual a tarefa pertence
- Inclui caminhos de arquivo exatos nas descrições

---

## Phase 1: Setup (Dependência nova)

**Purpose**: Adicionar `psutil` ao projeto. Bloqueia toda a implementação de detecção de hardware.

- [x] T001 Adicionar `psutil` ao `Backend/requirements.txt` e instalar no venv local

**Checkpoint**: `python -c "import psutil; print(psutil.cpu_count())"` retorna número inteiro sem erro.

---

## Phase 2: Foundational (Serviço de Detecção — bloqueia US1 e US2)

**Purpose**: Criar `services.py` com as constantes nomeadas e a função `get_host_hardware()`. Nenhuma user story pode ser implementada sem isso.

**⚠️ CRÍTICO**: US1 e US2 dependem deste phase. Concluir antes de qualquer task de user story.

- [x] T002 Criar `Backend/hardware_profiles/services.py` com constantes `OS_RESERVE_PERCENT = 0.10` e `OS_RESERVE_MIN_MB = 512` e stub da função `get_host_hardware()` (pode levantar `NotImplementedError` inicialmente)

**Checkpoint**: `from hardware_profiles.services import OS_RESERVE_PERCENT, OS_RESERVE_MIN_MB` funciona sem erro.

---

## Phase 3: User Story 1 — Criar Perfil com Validação de Hardware (Priority: P1) 🎯 MVP

**Goal**: Ao criar um perfil via `POST /api/v1/hardware-profiles/`, o sistema valida os recursos solicitados contra o hardware real do host (detectado via psutil) e rejeita com HTTP 400 se exceder, ou HTTP 503 se a detecção falhar.

**Independent Test**: Criar perfil com `vcpus=999` deve retornar 400 com mensagem indicando as vCPUs reais disponíveis. Criar perfil com psutil mockado para lançar exceção deve retornar 503.

### Testes para User Story 1 (TDD — escrever ANTES da implementação)

> **OBRIGATÓRIO**: Escreva estes testes primeiro e verifique que FALHAM antes de implementar.

- [x] T003 [P] [US1] Escrever testes unitários de `get_host_hardware()` em `Backend/tests/hardware_profiles/test_services.py`: detecta vcpus e ram_mb corretos com psutil mockado
- [x] T004 [P] [US1] Escrever testes do cálculo de reserva de SO em `Backend/tests/hardware_profiles/test_services.py`: `max(10%, 512 MB)` em hosts com RAM grande e RAM pequena (borda: host com 2 GB → reserva = 512 MB; host com 8 GB → reserva = 819 MB)
- [x] T005 [P] [US1] Escrever teste de `get_host_hardware()` quando psutil lança exceção em `Backend/tests/hardware_profiles/test_services.py`: deve propagar `ServiceUnavailable` ou exceção equivalente
- [x] T006 [P] [US1] Escrever testes de `POST /api/v1/hardware-profiles/` com vcpus acima do limite do host em `Backend/tests/hardware_profiles/test_views.py`: deve retornar 400 com campo `vcpus` e valor disponível
- [x] T007 [P] [US1] Escrever testes de `POST /api/v1/hardware-profiles/` com RAM acima do utilizável do host em `Backend/tests/hardware_profiles/test_views.py`: deve retornar 400 com campo `ram_value` e valor disponível em MB
- [x] T008 [P] [US1] Escrever testes de `POST /api/v1/hardware-profiles/` quando psutil falha em `Backend/tests/hardware_profiles/test_views.py`: deve retornar 503 e não criar perfil
- [x] T009 [P] [US1] Escrever testes de `POST /api/v1/hardware-profiles/` dentro dos limites em `Backend/tests/hardware_profiles/test_views.py`: deve retornar 201 (regressão — validações de US-01 ainda funcionam)

### Implementação para User Story 1

- [x] T010 [US1] Implementar `get_host_hardware()` em `Backend/hardware_profiles/services.py` usando `psutil.cpu_count()` e `psutil.virtual_memory().total`; capturar exceções e lançar `rest_framework.exceptions.ServiceUnavailable`
- [x] T011 [US1] Modificar `perform_create()` em `Backend/hardware_profiles/views.py` para chamar `get_host_hardware()`, comparar `vcpus` e `ram_mb` com os limites do host e lançar `ValidationError` com valores disponíveis se exceder
- [x] T012 [US1] Adicionar logging estruturado em `Backend/hardware_profiles/views.py` no `perform_create()`: logar `requested_vcpus`, `requested_ram_mb`, `host_vcpus`, `host_ram_usable_mb` e `result` (success/error/exceeds_host_capacity)

**Checkpoint**: `pytest Backend/tests/hardware_profiles/ -v` — todos os testes de US1 passando. Criar perfil com `vcpus=999` via curl retorna 400.

---

## Phase 4: User Story 2 — Consultar Recursos Disponíveis do Host (Priority: P2)

**Goal**: `GET /api/v1/hardware-profiles/host-info/` retorna `vcpus`, `ram_total_mb`, `ram_reserve_mb`, `ram_usable_mb` do host. HTTP 503 se detecção falhar.

**Independent Test**: `curl http://127.0.0.1:8000/api/v1/hardware-profiles/host-info/` retorna 200 com os 4 campos corretos (verificar `ram_reserve_mb = max(int(ram_total_mb * 0.10), 512)`).

### Testes para User Story 2 (TDD — escrever ANTES da implementação)

> **OBRIGATÓRIO**: Escreva estes testes primeiro e verifique que FALHAM antes de implementar.

- [x] T013 [P] [US2] Escrever teste de `GET /api/v1/hardware-profiles/host-info/` → 200 com campos `vcpus`, `ram_total_mb`, `ram_reserve_mb`, `ram_usable_mb` em `Backend/tests/hardware_profiles/test_views.py`
- [x] T014 [P] [US2] Escrever teste de `GET /api/v1/hardware-profiles/host-info/` quando psutil falha → 503 em `Backend/tests/hardware_profiles/test_views.py`

### Implementação para User Story 2

- [x] T015 [US2] Adicionar `HostHardwareSerializer` read-only em `Backend/hardware_profiles/serializers.py` com campos `vcpus`, `ram_total_mb`, `ram_reserve_mb`, `ram_usable_mb`
- [x] T016 [US2] Implementar `HostInfoView` (GET-only, `APIView`) em `Backend/hardware_profiles/views.py`: chama `get_host_hardware()`, serializa e retorna 200; captura `ServiceUnavailable` e retorna 503
- [x] T017 [US2] Adicionar `path("host-info/", HostInfoView.as_view(), name="host-info")` em `Backend/hardware_profiles/urls.py`
- [x] T018 [US2] Adicionar logging estruturado em `Backend/hardware_profiles/views.py` no `HostInfoView.get()`: logar `vcpus`, `ram_total_mb`, `ram_usable_mb` e `result`

**Checkpoint**: `pytest Backend/tests/hardware_profiles/ -v` — todos os testes passando. `curl http://127.0.0.1:8000/api/v1/hardware-profiles/host-info/` retorna 200 com valores reais do host.

---

## Phase 5: Polish & Validação Final

**Purpose**: Garantir que todas as funcionalidades funcionam em conjunto e que as regressões da US-01 não foram introduzidas.

- [x] T019 [P] Executar suite completa de testes: `pytest Backend/tests/ -v` e confirmar que TODOS os testes passam (incluindo os 46 da US-01 mais os novos da US-04)
- [ ] T020 Executar os 6 cenários do `specs/004-validar-perfil-hardware/quickstart.md` manualmente com o servidor rodando e confirmar resultados esperados

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências — pode começar imediatamente.
- **Foundational (Phase 2)**: Depende de Phase 1 — BLOQUEIA US1 e US2.
- **US1 (Phase 3)**: Depende de Phase 2 — testes primeiro, depois implementação.
- **US2 (Phase 4)**: Depende de Phase 2 — pode rodar em paralelo com US1 se houver dois desenvolvedores; `get_host_hardware()` (T010) deve estar completo para T016.
- **Polish (Phase 5)**: Depende de US1 e US2 completos.

### User Story Dependencies

- **US1 (P1)**: Pode começar após Phase 2. Sem dependência de US2.
- **US2 (P2)**: Pode começar após Phase 2. Depende de `get_host_hardware()` (T010 de US1) para implementar T016.
  - Alternativa: mockar `get_host_hardware()` em T016 até T010 estar pronto.

### Within Each User Story

- Testes DEVEM ser escritos e FALHAR antes da implementação (TDD).
- Testes [P] entre si (T003-T009 e T013-T014) podem rodar em paralelo.
- T010 → T011 → T012 (sequencial dentro de US1).
- T015 → T016 → T017 → T018 (sequencial dentro de US2).

### Parallel Opportunities

- T003, T004, T005, T006, T007, T008, T009 podem ser escritos em paralelo (mesmo arquivo de teste, sem conflito lógico).
- T013 e T014 podem ser escritos em paralelo.
- US1 e US2 podem ser implementados em paralelo por desenvolvedores diferentes após Phase 2.

---

## Parallel Example: User Story 1

```bash
# Escrever todos os testes de US1 em paralelo (arquivo test_services.py + test_views.py):
Tarefa: T003 — get_host_hardware() detecta vcpus/ram corretos
Tarefa: T004 — cálculo de reserva max(10%, 512 MB)
Tarefa: T005 — get_host_hardware() propaga ServiceUnavailable
Tarefa: T006 — POST vcpus acima do limite → 400
Tarefa: T007 — POST RAM acima do utilizável → 400
Tarefa: T008 — POST com psutil falhando → 503
Tarefa: T009 — POST dentro dos limites → 201 (regressão)

# Depois, implementação sequencial:
T010 → T011 → T012
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Setup (T001)
2. Completar Phase 2: Foundational (T002)
3. Escrever testes de US1 (T003–T009)
4. Implementar US1 (T010–T012)
5. **PARAR E VALIDAR**: `pytest tests/ -v` + `POST /api/v1/hardware-profiles/` com vcpus=999
6. Demonstrar/fazer PR do MVP se aprovado

### Incremental Delivery

1. Setup + Foundational → Detecção de hardware funcional
2. US1 → Validação na criação → MVP! Perfis impossíveis são bloqueados.
3. US2 → Endpoint de consulta → UX melhorada, usuário sabe os limites antes de criar.
4. Polish → Suite completa passando.

### Parallel Team Strategy

Com dois desenvolvedores após Phase 2:

- **Dev A**: US1 (T003–T012) — validação no POST
- **Dev B**: US2 (T013–T018) — endpoint GET host-info

---

## Notes

- [P] = arquivos diferentes ou seções independentes, sem dependências incompletas
- [Story] rastreia cada tarefa até a user story de origem
- Cada user story é completável e testável de forma independente
- Verificar que testes falham ANTES de implementar (TDD — Princípio II da constituição)
- Fazer commit após cada fase ou grupo lógico
- Parar nos checkpoints para validar a story antes de avançar
- Evitar: tarefas vagas, conflitos no mesmo arquivo, dependências cross-story que quebrem independência

---

## Phase 6: Convergence

- [x] T021 Adicionar try/except em `perform_create()` em `Backend/hardware_profiles/views.py` para capturar `HardwareDetectionError` e emitir `logger.error()` com campos `component`, `operation`, `profile_name`, `result="error"`, `reason` antes de re-raise; atualizar teste correspondente para verificar que o log é emitido per FR-010 + Constitution III (missing)
- [x] T022 Adicionar try/except em `HostInfoView.get()` em `Backend/hardware_profiles/views.py` para capturar `HardwareDetectionError` e emitir `logger.error()` com campos `component`, `operation`, `result="error"`, `reason` antes de re-raise; atualizar teste correspondente para verificar que o log é emitido per FR-010 + Constitution III (missing)
- [x] T023 [P] Adicionar campo `ram_reserve_mb` às entradas de log de sucesso e de rejeição em `perform_create()` em `Backend/hardware_profiles/views.py` per FR-009 (partial)
- [x] T024 [P] Adicionar campo `ram_reserve_mb` à entrada de log de sucesso em `HostInfoView.get()` em `Backend/hardware_profiles/views.py` per FR-009 (partial)
- [x] T025 [P] Remover variáveis mortas `ram_value` (linha 21) e `ram_unit` (linha 22) de `perform_create()` em `Backend/hardware_profiles/views.py` — nunca usadas após serem atribuídas (unrequested)
