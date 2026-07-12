---
description: "Task list for US-02 — Edição de Perfil de Hardware"
---

# Tasks: Edição de Perfil de Hardware

**Input**: Design documents from `specs/002-editar-perfil-hardware/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos distintos, sem dependências incompletas)
- **[Story]**: A qual User Story pertence ([US1], [US2], [US3])

---

## Phase 1: Setup

**Purpose**: Nenhuma setup adicional necessária — projeto Django já está rodando, app `hardware_profiles` existe, sem nova migration.

> ✅ Pular direto para Phase 2.

---

## Phase 2: Foundational (Pré-requisito bloqueante)

**Purpose**: Corrigir o serializer existente. Sem isso, US1 e US2 não funcionam — a validação de unicidade de nome quebra no update e a conversão de RAM não é executada.

**⚠️ CRÍTICO**: Nenhuma user story pode ser implementada antes desta fase.

- [x] T001 Corrigir `validate_name` em `Backend/hardware_profiles/serializers.py` para excluir `self.instance.pk` na query de unicidade quando em modo update (`qs.exclude(pk=self.instance.pk)` se `self.instance` existir)
- [x] T002 Adicionar método `update()` em `Backend/hardware_profiles/serializers.py` que extrai `ram_value`/`ram_unit` de `validated_data`, converte para `ram_mb` (GB×1024, MB×1) e delega para `super().update()`

**Checkpoint**: Serializer preparado para update — pode prosseguir com as User Stories.

---

## Phase 3: User Story 1 — Editar Campos de um Perfil Existente (Priority: P1) 🎯 MVP

**Goal**: Expor endpoint `GET/PUT/PATCH /api/v1/hardware-profiles/<pk>/` que permite editar nome, vCPUs e RAM de um perfil existente, com validação de hardware do host reutilizada.

**Independent Test**: Criar um perfil via POST, editar via PUT alterando todos os campos, verificar HTTP 200 com os novos valores; editar via PATCH alterando só vCPUs, verificar que nome e RAM ficaram inalterados.

### Implementação — US1

- [x] T003 [US1] Adicionar `HardwareProfileRetrieveUpdateView` em `Backend/hardware_profiles/views.py` estendendo `generics.RetrieveUpdateAPIView` com `queryset`, `serializer_class` e método `perform_update` que chama `get_host_hardware()`, compara vCPUs e RAM com o host, levanta `ValidationError` com os valores disponíveis se exceder, salva e loga (JSON estruturado com `profile_id`, valores antes/depois, resultado)
- [x] T004 [US1] Registrar `path("<pk>/", HardwareProfileRetrieveUpdateView.as_view(), name="hardware-profile-detail")` em `Backend/hardware_profiles/urls.py`

### Testes — US1

- [x] T005 [P] [US1] Adicionar `TestUpdateHardwareProfile` em `Backend/tests/hardware_profiles/test_views.py` com casos: PUT retorna 200 com todos os campos alterados; campos de resposta corretos (`id`, `name`, `vcpus`, `ram_display`, `created_at`)
- [x] T006 [P] [US1] Adicionar casos de PATCH em `TestUpdateHardwareProfile` em `Backend/tests/hardware_profiles/test_views.py`: PATCH com apenas `vcpus` mantém nome e RAM; PATCH com apenas `name` mantém vCPUs e RAM; PATCH com `ram_value`+`ram_unit` atualiza RAM corretamente
- [x] T007 [P] [US1] Adicionar `TestRetrieveHardwareProfile` em `Backend/tests/hardware_profiles/test_views.py`: GET `<pk>/` retorna 200 com dados do perfil; GET com `pk` inexistente retorna 404
- [x] T008 [P] [US1] Adicionar casos de update no serializer em `Backend/tests/hardware_profiles/test_serializers.py`: update com `ram_unit=GB` converte corretamente para `ram_mb`; update com `ram_unit=MB` armazena valor direto; renomear para o mesmo nome não falha unicidade

**Checkpoint**: `GET/PUT/PATCH /api/v1/hardware-profiles/<pk>/` funcional e testado. Rodar `pytest tests/hardware_profiles/ -v` — todos os testes devem passar.

---

## Phase 4: User Story 2 — Rejeitar Edição com Dados Inválidos (Priority: P2)

**Goal**: Garantir que todas as validações (formato, unicidade, limites do host, falha de detecção) são aplicadas e retornam mensagens claras.

**Independent Test**: Tentar PUT com nome duplicado de outro perfil → HTTP 400 com mensagem de unicidade. Tentar PATCH com vCPUs acima do host → HTTP 400 com o total disponível. Ambos sem alterar o banco.

### Testes — US2

- [x] T009 [P] [US2] Adicionar `TestUpdateHardwareProfileValidation` em `Backend/tests/hardware_profiles/test_views.py`: PUT com nome de outro perfil retorna 400 com mensagem de duplicidade; PATCH com mesmo nome do próprio perfil retorna 200 (não falha unicidade)
- [x] T010 [P] [US2] Adicionar em `TestUpdateHardwareProfileValidation` em `Backend/tests/hardware_profiles/test_views.py`: PUT com nome em maiúsculas retorna 400; PUT com nome com espaço retorna 400; PUT com nome começando em hífen retorna 400
- [x] T011 [P] [US2] Adicionar em `TestUpdateHardwareProfileValidation` em `Backend/tests/hardware_profiles/test_views.py`: PUT com `vcpus=0` retorna 400; PUT com `vcpus` negativo retorna 400
- [x] T012 [P] [US2] Adicionar em `TestUpdateHardwareProfileValidation` em `Backend/tests/hardware_profiles/test_views.py`: PATCH com `vcpus` acima do host retorna 400 com mensagem contendo o total de vCPUs disponíveis; perfil não é alterado no banco
- [x] T013 [P] [US2] Adicionar em `TestUpdateHardwareProfileValidation` em `Backend/tests/hardware_profiles/test_views.py`: PATCH com `ram_value` acima da RAM utilizável do host retorna 400 com mensagem contendo o valor disponível; perfil não é alterado no banco
- [x] T014 [P] [US2] Adicionar em `TestUpdateHardwareProfileValidation` em `Backend/tests/hardware_profiles/test_views.py`: PUT quando `get_host_hardware()` lança `HardwareDetectionError` retorna 503; perfil não é alterado
- [x] T015 [P] [US2] Adicionar caso de PATCH interdependente em `Backend/tests/hardware_profiles/test_serializers.py`: PATCH com `ram_value` sem `ram_unit` retorna 400; PATCH com `ram_unit` sem `ram_value` retorna 400

**Checkpoint**: Todas as rejeições funcionam e retornam mensagens claras. Nenhuma edição inválida persiste no banco.

---

## Phase 5: User Story 3 — Preservar Resultados de Benchmarks Anteriores (Priority: P3)

**Goal**: Garantir que `ExecutionLog` existente não é afetado pela edição do perfil referenciado.

**Independent Test**: Criar um `ExecutionLog` com FK para o perfil, editar o perfil, verificar que o `ExecutionLog` ainda existe e está associado ao mesmo perfil.

### Testes — US3

- [x] T016 [US3] Adicionar `TestUpdatePreservesExecutionLogs` em `Backend/tests/hardware_profiles/test_views.py`: criar `ExecutionLog` (de `execucao_benchmark`) referenciando o perfil, editar o perfil via PUT, verificar que o log ainda existe com `profile_id` correto e todos os campos intactos

**Checkpoint**: Edição de perfil não quebra integridade referencial com logs de execução.

---

## Phase Final: Polish & Cross-Cutting Concerns

- [x] T017 [P] Verificar log JSON de `update_profile` em `Backend/hardware_profiles/views.py`: confirmar que campos `profile_id`, `old_name`, `new_name`, `old_vcpus`, `new_vcpus`, `old_ram_mb`, `new_ram_mb`, `host_vcpus`, `host_ram_usable_mb`, `result` estão presentes no log de sucesso e de erro
- [x] T018 Rodar suite completa de testes: `cd Backend && .\.venv\Scripts\pytest tests/hardware_profiles/ -v` — todos os testes (existentes + novos) devem passar sem regressões
- [x] T019 Validar cenários do quickstart.md manualmente com servidor rodando: executar os 8 cenários de `specs/002-editar-perfil-hardware/quickstart.md` e confirmar resultados esperados

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 2 (Foundational)**: Começa imediatamente — sem pré-requisitos
- **Phase 3 (US1)**: Depende de T001 e T002 (Phase 2) — BLOQUEADA até lá
- **Phase 4 (US2)**: Depende de T003 e T004 (Phase 3) — o código de validação vive na view
- **Phase 5 (US3)**: Depende de T003 e T004 (Phase 3) — precisa do endpoint de update
- **Phase Final**: Depende de todas as fases anteriores

### Dependências dentro de cada fase

```
T001 → T002 (mesmo arquivo, sequencial)
T002 → T003 → T004 (serializer → view → url)
T004 → T005, T006, T007, T008 (endpoint pronto, testes em paralelo)
T004 → T009..T015 (endpoint pronto, testes em paralelo)
T004 → T016 (endpoint pronto)
```

### Oportunidades de Paralelismo

- T005, T006, T007, T008 podem rodar em paralelo (arquivos diferentes ou seções independentes)
- T009 a T015 podem rodar em paralelo entre si
- T017 pode rodar em paralelo com T018

---

## Parallel Example: User Story 1

```
# Após T003 + T004 estarem prontos:
Paralelo A: T005 — testes PUT sucesso
Paralelo B: T006 — testes PATCH parcial
Paralelo C: T007 — testes GET detalhe
Paralelo D: T008 — testes serializer update
```

---

## Implementation Strategy

### MVP (User Story 1 apenas)

1. Completar Phase 2: T001 → T002
2. Completar Phase 3: T003 → T004 → [T005, T006, T007, T008 em paralelo]
3. **PARAR E VALIDAR**: `pytest tests/hardware_profiles/ -v` + cenários 2-5 do quickstart.md
4. Demonstrar GET/PUT/PATCH funcionando

### Entrega Incremental

1. Phase 2 + Phase 3 → US1 pronta → demo
2. Phase 4 → US2 pronta (validações) → demo
3. Phase 5 → US3 pronta (preservação histórico) → demo
4. Polish → entrega final

---

## Notes

- [P] = arquivos distintos ou seções independentes, sem dependências incompletas
- T001 e T002 tocam o mesmo arquivo (`serializers.py`) — executar sequencialmente
- T003 e T004 tocam arquivos distintos (`views.py` e `urls.py`) — podem ser feitos em paralelo após T002
- O comportamento de US2 (rejeições) depende do mesmo código de US1 (view + serializer) — não há implementação separada, apenas mais testes
- US3 não requer código novo: a integridade referencial é garantida pelo FK do Django; a task é só o teste de confirmação

---

## Phase 6: Convergência

- [x] T020 [P] Incluir valores solicitados (`requested_name`, `requested_vcpus`, `requested_ram_mb`) no bloco `logger.error` do caminho `HardwareDetectionError` em `Backend/hardware_profiles/views.py` (linha ~112-122) para satisfazer FR-011 "campos alterados (antes e depois)" em toda operação de edição (partial)
- [x] T021 [P] Adicionar teste `test_patch_empty_payload_returns_200_noop` em `TestUpdateHardwareProfile` em `Backend/tests/hardware_profiles/test_views.py`: PATCH com body `{}` deve retornar 200 e deixar todos os campos do perfil inalterados, confirmando comportamento no-op documentado no edge case do spec (missing)
