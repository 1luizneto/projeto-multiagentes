---
description: "Task list — US-01 Criar Perfil de Hardware"
---

# Tasks: Criar Perfil de Hardware (US-01)

**Input**: Design documents from `specs/001-criar-perfil-hardware/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅

**Tests**: Incluídos — obrigatórios por constituição (Princípio II: Testes Automatizados no Core).
Seguir ciclo Red-Green-Refactor: escrever testes → confirmar falha → implementar → verde.

**Organization**: Tarefas agrupadas por user story para entrega e teste independentes.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: US1 = Criar Perfil | US2 = Listar Perfis
- Caminhos absolutos a partir de `Backend/`

## Path Conventions

- **App**: `Backend/hardware_profiles/`
- **Tests**: `Backend/tests/hardware_profiles/`
- **Config**: `Backend/config/`
- **Management command**: `Backend/hardware_profiles/management/commands/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Preparar dependências, configuração de testes e estrutura de diretórios.

- [x] T001 Criar `Backend/requirements.txt` com: `django`, `djangorestframework`, `pytest`, `pytest-django`, `python-json-logger`
- [x] T002 [P] Criar `Backend/pytest.ini` com `DJANGO_SETTINGS_MODULE = config.settings` e `python_files = test_*.py`
- [x] T003 [P] Criar `Backend/tests/__init__.py` e `Backend/tests/hardware_profiles/__init__.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Infraestrutura core que DEVE estar completa antes de qualquer US poder ser implementada.

**⚠️ CRÍTICO**: Nenhuma US pode começar antes desta fase estar completa.

- [x] T004 Criar estrutura do app `hardware_profiles` em `Backend/hardware_profiles/` (`__init__.py`, `apps.py`, `admin.py`, `models.py`, `serializers.py`, `views.py`, `urls.py`, `migrations/__init__.py`, `management/__init__.py`, `management/commands/__init__.py`)
- [x] T005 [P] Registrar `'hardware_profiles'` em `INSTALLED_APPS` e adicionar `DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'` em `Backend/config/settings.py`
- [x] T006 [P] Configurar bloco `LOGGING` com handler JSON via `python-json-logger` (logger `hardware_profiles`, nível INFO) em `Backend/config/settings.py`
- [x] T007 Adicionar prefixo `/api/v1/` e `include('hardware_profiles.urls')` em `Backend/config/urls.py` (depende de T004)
- [x] T008 Criar `Backend/tests/hardware_profiles/conftest.py` com fixture `api_client` (APIClient do DRF) e factory `make_profile` (cria HardwareProfile via `HardwareProfile.objects.create`)

**Checkpoint**: Foundation ready — implementação das USs pode começar.

---

## Phase 3: User Story 1 — Criar Perfil de Hardware (Priority: P1) 🎯 MVP

**Goal**: Endpoint POST que valida, persiste e loga cada tentativa de criação de perfil de hardware.

**Independent Test**: `POST /api/v1/hardware-profiles/` com `{"name":"2cpu-1gb","vcpus":2,"ram_value":1,"ram_unit":"GB"}` retorna 201 e o perfil aparece no banco.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 1

- [x] T009 [P] [US1] Escrever testes de model em `Backend/tests/hardware_profiles/test_models.py`: validação de regex do nome, unicidade, vcpus mínimo (1), ram_mb mínimo (1), propriedade `ram_display` (1024 MB→"1 GB", 4096 MB→"4 GB", 512 MB→"512 MB")
- [x] T010 [P] [US1] Escrever testes de serializer em `Backend/tests/hardware_profiles/test_serializers.py`: campo obrigatório ausente, nome com espaço/maiúscula/caracter especial, vcpus=0, vcpus=-1, ram_value=0, ram_unit inválido ("KB"), conversão GB→MB correta (4 GB = 4096 MB), sucesso completo
- [x] T011 [P] [US1] Escrever testes de endpoint POST em `Backend/tests/hardware_profiles/test_views.py`: 201 com body correto, 400 nome duplicado (mensagem no campo `name`), 400 vcpus negativo, 400 ram_value não-numérico, 400 formato de nome inválido

### Implementação para User Story 1

- [x] T012 [US1] Implementar `HardwareProfile` model em `Backend/hardware_profiles/models.py`: campos `name` (CharField unique), `vcpus` (PositiveIntegerField), `ram_mb` (PositiveIntegerField), `created_at` (auto_now_add); validators de regex e mínimo; propriedade `ram_display`; `Meta.ordering = ['name']` (depende de T009 falhando)
- [x] T013 [US1] Gerar migration inicial: `python manage.py makemigrations hardware_profiles` → cria `Backend/hardware_profiles/migrations/0001_initial.py` (depende de T012)
- [x] T014 [US1] Implementar `HardwareProfileSerializer` em `Backend/hardware_profiles/serializers.py`: campos de entrada (`name`, `vcpus`, `ram_value`, `ram_unit`), campos de saída (`id`, `name`, `vcpus`, `ram_display`, `created_at`), `validate_name` (regex), `validate_vcpus` (≥1), `validate_ram_value` (≥1), `validate_ram_unit` ("MB"|"GB"), `create()` com conversão `ram_mb` (depende de T010 falhando, T012)
- [x] T015 [US1] Implementar `HardwareProfileListCreateView` (DRF `ListCreateAPIView`) em `Backend/hardware_profiles/views.py`: `queryset`, `serializer_class`, override de `perform_create()` com logging JSON estruturado (sucesso e falha via `try/except`) (depende de T011 falhando, T014)
- [x] T016 [US1] Configurar roteamento em `Backend/hardware_profiles/urls.py`: `path('', HardwareProfileListCreateView.as_view(), name='hardware-profile-list-create')` (depende de T015)
- [x] T017 [P] [US1] Registrar `HardwareProfile` em `Backend/hardware_profiles/admin.py` com `list_display = ('name', 'vcpus', 'ram_display', 'created_at')` (depende de T012)
- [x] T018 [US1] Implementar management command `seed_hardware_profiles` em `Backend/hardware_profiles/management/commands/seed_hardware_profiles.py`: lista dos 6 perfis-base, `get_or_create` por nome, stdout informando criado/pulado para cada perfil (depende de T012)

**Checkpoint**: User Story 1 totalmente funcional e testável de forma independente.
Rodar: `pytest Backend/tests/hardware_profiles/test_models.py Backend/tests/hardware_profiles/test_serializers.py Backend/tests/hardware_profiles/test_views.py -v`

---

## Phase 4: User Story 2 — Listar Perfis de Hardware (Priority: P2)

**Goal**: Endpoint GET retorna todos os perfis cadastrados, ordenados alfabeticamente, com campos corretos.

**Independent Test**: Após `seed_hardware_profiles`, `GET /api/v1/hardware-profiles/` retorna os 6 perfis em ordem alfabética. `GET` em banco vazio retorna `[]`.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 2

- [x] T019 [P] [US2] Adicionar testes de listagem em `Backend/tests/hardware_profiles/test_views.py`: GET 200 com banco vazio retorna `[]`, GET 200 com 3 perfis retorna todos com campos `id/name/vcpus/ram_display/created_at`, ordenação alfabética correta (inserir fora de ordem, verificar ordem na resposta)

### Implementação para User Story 2

- [x] T020 [US2] Verificar que a listagem funciona via `ListCreateAPIView` já implementada em T015; se necessário ajustar `get_queryset()` em `Backend/hardware_profiles/views.py` (depende de T019 falhando, T015)

**Checkpoint**: User Stories 1 e 2 funcionam de forma independente. Rodar seed + GET e confirmar 6 perfis em ordem.

---

## Phase 5: Polish & Cross-Cutting Concerns

**Purpose**: Validação final, qualidade e cobertura transversal.

- [x] T021 [P] Executar suíte completa e corrigir falhas: `pytest Backend/tests/hardware_profiles/ -v --tb=short`
- [x] T022 Validar os 7 cenários de `specs/001-criar-perfil-hardware/quickstart.md` manualmente (curl + seed command)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências — iniciar imediatamente
- **Foundational (Phase 2)**: Depende de Phase 1 completa — BLOQUEIA todas as USs
- **US1 (Phase 3)**: Depende de Phase 2 completa
- **US2 (Phase 4)**: Depende de T015 (view já implementa list via ListCreateAPIView)
- **Polish (Phase 5)**: Depende de todas as USs desejadas

### User Story Dependencies

- **US1 (P1)**: Pode começar após Phase 2 — sem dependência de outras USs
- **US2 (P2)**: Implementação já coberta por T015; somente testes (T019) e verificação (T020) adicionais

### Within US1

1. Testes T009, T010, T011 (paralelos) → confirmar falha
2. T012 (model) → T013 (migration)
3. T014 (serializer, depende de T012)
4. T015 (view, depende de T014)
5. T016 (urls, depende de T015) | T017 paralelo após T012 | T018 paralelo após T012

### Parallel Opportunities

- T002 e T003 com T001
- T005, T006 com T004 (arquivos diferentes em settings.py)
- T009, T010, T011 (testes de arquivos diferentes)
- T017, T018 com T015/T016 (após T012)
- T019 com T018 (arquivo de testes vs. management command)
- T021 com T022 (independentes)

---

## Parallel Example: User Story 1

```bash
# Escrever todos os testes de US1 em paralelo (arquivos diferentes):
Task: T009 — test_models.py
Task: T010 — test_serializers.py
Task: T011 — test_views.py (POST scenarios)

# Após T012 (model), em paralelo:
Task: T017 — admin.py
Task: T018 — seed command
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Setup
2. Completar Phase 2: Foundational (CRÍTICO — bloqueia tudo)
3. Completar Phase 3: User Story 1
4. **PARAR e VALIDAR**: `pytest Backend/tests/hardware_profiles/ -v` + quickstart Cenários 1-4 e 6
5. Demo: criar perfil via curl, listar, confirmar seeding

### Incremental Delivery

1. Setup + Foundational → infraestrutura pronta
2. US1 → POST endpoint funcional → demo e checkpoint
3. US2 → GET list com testes → checkpoint final
4. Polish → suíte completa verde, quickstart validado

---

## Notes

- `[P]` = arquivos diferentes, sem dependências pendentes
- Testes DEVEM falhar antes da implementação (Red-Green-Refactor — Princípio II da constituição)
- Migration gerada com `makemigrations`, não criada manualmente
- `seed_hardware_profiles` usa `get_or_create` — seguro rodar múltiplas vezes
- `ListCreateAPIView` do DRF entrega list + create em uma só view — US2 tem implementação mínima
- Commit recomendado após cada checkpoint (T013 após model+migration, T016 após view+urls, T018 após seed)
