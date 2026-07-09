---
description: "Task list for US-03 — Exclusão de Perfil de Hardware"
---

# Tasks: Exclusão de Perfil de Hardware

**Input**: Design documents from `specs/003-excluir-perfil-hardware/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivos distintos, sem dependências incompletas)
- **[Story]**: A qual User Story pertence ([US1], [US2], [US3])

---

## Phase 1: Setup

**Purpose**: Nenhuma setup adicional necessária — projeto Django já está rodando, apps `hardware_profiles` e `execucao_benchmark` já existem.

> ✅ Pular direto para Phase 2.

---

## Phase 2: Foundational (Pré-requisito bloqueante)

**Purpose**: Corrigir a FK `ExecutionLog.profile` (hoje `on_delete=CASCADE`) antes de expor qualquer endpoint de exclusão. Sem isso, excluir um perfil referenciado apagaria em cascata os `ExecutionLog` associados, violando FR-006 desde o primeiro teste manual.

**⚠️ CRÍTICO**: Nenhuma user story pode ser implementada/testada antes desta fase.

- [X] T001 Alterar o campo `profile` em `Backend/execucao_benchmark/models.py`: trocar `on_delete=models.CASCADE` por `on_delete=models.SET_NULL` e adicionar `null=True`
- [X] T002 Gerar a migration com `cd Backend && python manage.py makemigrations execucao_benchmark`; revisar o arquivo gerado em `Backend/execucao_benchmark/migrations/` e confirmar que é apenas um `AlterField` em `profile` (sem backfill necessário, campo passa de não-nulo para nulável)
- [X] T003 [P] Rodar `Backend/execucao_benchmark/tests.py` existentes e confirmar que nenhum teste assume `profile` como obrigatório/not-null; ajustar se necessário

**Checkpoint**: FK de `ExecutionLog` pronta para preservar registros na exclusão de perfis — pode prosseguir com as User Stories.

---

## Phase 3: User Story 1 — Excluir um Perfil Existente (Priority: P1) 🎯 MVP

**Goal**: Expor `DELETE /api/v1/hardware-profiles/<pk>/?confirm=true` que remove permanentemente o perfil.

**Independent Test**: Criar um perfil via POST, excluir via DELETE com `confirm=true`, verificar HTTP 204 e que o perfil não aparece mais em GET/listagem.

### Implementação — US1

- [X] T004 [US1] Renomear `HardwareProfileRetrieveUpdateView` para `HardwareProfileDetailView` em `Backend/hardware_profiles/views.py`, herdando de `generics.RetrieveUpdateDestroyAPIView` (mantendo `queryset`, `serializer_class` e `perform_update` já existentes); adicionar override de `destroy(self, request, *args, **kwargs)` que: (1) lê `request.query_params.get("confirm")`; (2) se o valor não for exatamente a string `"true"`, loga `logger.warning` (component, operation="delete_profile", result="error", reason="confirmation_required") e retorna `Response({"detail": "Confirmação obrigatória: envie o parâmetro confirm=true para excluir este perfil."}, status=400)` sem tocar no banco; (3) se `confirm=true`, chama `self.get_object()` (dispara 404 automático se inexistente), executa `self.perform_destroy(instance)`, loga `logger.info` (profile_id, name, confirm_provided=True, result="success") e retorna `Response(status=204)`
- [X] T005 [US1] Atualizar o import em `Backend/hardware_profiles/urls.py` de `HardwareProfileRetrieveUpdateView` para `HardwareProfileDetailView` (mesma rota `<pk>/`, sem alteração de path)

### Testes — US1

- [X] T006 [P] [US1] Adicionar `TestDeleteHardwareProfile` em `Backend/tests/hardware_profiles/test_views.py` com: `test_delete_with_confirm_true_returns_204` (cria perfil, DELETE `?confirm=true`, assert 204, GET subsequente no mesmo id retorna 404); `test_delete_removes_profile_from_listing` (após exclusão, GET na listagem não contém mais o perfil excluído)

**Checkpoint**: `DELETE /api/v1/hardware-profiles/<pk>/?confirm=true` funcional e testado. Rodar `pytest tests/hardware_profiles/ -v`.

---

## Phase 4: User Story 2 — Exigir Confirmação Antes de Excluir (Priority: P1)

**Goal**: Garantir que a exclusão é sempre rejeitada sem o parâmetro `confirm=true`, sem alterar o perfil.

**Independent Test**: Tentar DELETE sem `confirm` → HTTP 400, perfil continua existindo (GET retorna 200); repetir com `confirm=true` → HTTP 204.

### Testes — US2

- [X] T007 [P] [US2] Em `TestDeleteHardwareProfile` (`Backend/tests/hardware_profiles/test_views.py`): `test_delete_without_confirm_returns_400_and_keeps_profile` (DELETE sem query param `confirm`, assert 400 com o `detail` do contrato, assert GET subsequente ainda retorna 200 com o perfil intacto)
- [X] T008 [P] [US2] Em `TestDeleteHardwareProfile`: `test_delete_with_invalid_confirm_value_returns_400`, parametrizado com `confirm=yes`, `confirm=1`, `confirm=false`, `confirm=TRUE` (maiúsculo) — todos devem retornar 400 e manter o perfil intacto
- [X] T009 [P] [US2] Em `TestDeleteHardwareProfile`: `test_delete_nonexistent_profile_returns_404` (DELETE em `pk` inexistente com `confirm=true` → 404) e `test_delete_same_profile_twice_returns_404_on_second_call` (excluir com sucesso, repetir a mesma chamada → 404)

**Checkpoint**: Toda exclusão sem confirmação válida é rejeitada; nenhum caso altera o perfil indevidamente.

---

## Phase 5: User Story 3 — Preservar Resultados de Benchmarks Anteriores (Priority: P2)

**Goal**: Confirmar que excluir um perfil referenciado por `ExecutionLog` não remove os registros de execução — apenas anula o vínculo (`profile=NULL`), graças à Phase 2.

**Independent Test**: Criar perfil + `ExecutionLog` referenciando-o, excluir o perfil, verificar que o `ExecutionLog` ainda existe com `profile` nulo e demais campos intactos.

### Testes — US3

- [X] T010 [US3] Adicionar `TestDeletePreservesExecutionLogs` em `Backend/tests/hardware_profiles/test_views.py`: importar `ExecutionLog` de `execucao_benchmark.models`, criar um perfil e um `ExecutionLog` referenciando-o (com `image`, `container_id`, `exit_code`, `duration_seconds` preenchidos), excluir o perfil via `DELETE ?confirm=true`, então buscar o `ExecutionLog` pelo `pk` e assertar que: (1) ele ainda existe; (2) `execution_log.profile` é `None`; (3) todos os demais campos permanecem com os valores originais

**Checkpoint**: Exclusão de perfil não corrompe nem remove histórico de execuções.

---

## Phase Final: Polish & Cross-Cutting Concerns

- [X] T011 [P] Validar o log estruturado de `delete_profile` em `Backend/hardware_profiles/views.py`: confirmar que os campos `profile_id`, `profile_name`, `confirm_provided` e `result` estão presentes tanto no log de sucesso quanto no de rejeição (FR-007) — campo renomeado de `name` para `profile_name` durante a implementação, pois `name` colide com um atributo reservado do `LogRecord` do Python `logging` (`KeyError: Attempt to overwrite 'name'`)
- [X] T012 Rodar a suíte completa: `cd Backend && .\.venv\Scripts\pytest tests/hardware_profiles/ execucao_benchmark/tests.py -v` — todos os testes (existentes + novos) devem passar sem regressões
- [X] T013 Validar os 8 cenários de `specs/003-excluir-perfil-hardware/quickstart.md` manualmente com o servidor rodando

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 2 (Foundational)**: Começa imediatamente — sem pré-requisitos. BLOQUEIA todas as user stories.
- **Phase 3 (US1)**: Depende de T001–T003 (Phase 2)
- **Phase 4 (US2)**: Depende de T004–T005 (Phase 3) — mesmo código, mais testes
- **Phase 5 (US3)**: Depende de T001–T003 (Phase 2) e T004–T005 (Phase 3)
- **Phase Final**: Depende de todas as fases anteriores

### Dependências dentro de cada fase

```
T001 → T002 → T003 (model → migration → validação de testes existentes)
T003 → T004 → T005 (foundational pronto → view → url)
T005 → T006 (endpoint pronto, teste de sucesso)
T005 → T007, T008, T009 (endpoint pronto, testes de confirmação em paralelo)
T005 → T010 (endpoint pronto, teste de preservação)
```

### Oportunidades de Paralelismo

- T006 pode rodar em paralelo com nada antes de T005 estar pronto; depois disso, T006–T009 podem ser escritos/rodados em paralelo entre si (mesma classe de teste, mas casos independentes)
- T011 pode rodar em paralelo com T012

---

## Parallel Example: User Story 1 + 2

```
# Após T004 + T005 estarem prontos:
Paralelo A: T006 — sucesso (204 + some da listagem)
Paralelo B: T007 — sem confirm (400 + perfil intacto)
Paralelo C: T008 — confirm inválido (400, parametrizado)
Paralelo D: T009 — 404 (inexistente + repetição)
```

---

## Implementation Strategy

### MVP (User Story 1 apenas)

1. Completar Phase 2: T001 → T002 → T003 (correção da FK é pré-requisito de segurança de dados, não pode ser pulada mesmo para um MVP)
2. Completar Phase 3: T004 → T005 → T006
3. **PARAR E VALIDAR**: `pytest tests/hardware_profiles/ -v` + cenários 1 e 4 do quickstart.md
4. Demonstrar DELETE com confirmação funcionando

### Entrega Incremental

1. Phase 2 → FK segura → pré-requisito para tudo
2. Phase 3 → US1 pronta (exclusão básica) → demo
3. Phase 4 → US2 pronta (confirmação obrigatória) → demo
4. Phase 5 → US3 pronta (preservação de histórico) → demo
5. Polish → entrega final

---

## Notes

- [P] = arquivos distintos ou casos de teste independentes na mesma classe, sem dependências incompletas
- T001–T003 tocam `execucao_benchmark` (app diferente de `hardware_profiles`) — escopo adicionado durante o planejamento desta US ao descobrir que a FK existente usava `CASCADE` (ver `research.md`, Decisão 3); é bloqueante para não arriscar apagar dados de execução durante os próprios testes das fases seguintes
- T004 e T005 tocam arquivos distintos (`views.py` e `urls.py`) — mas T005 depende de T004 existir (import do nome correto da classe)
- O comportamento de US2 (rejeições) depende do mesmo código de US1 (`destroy()` na view) — não há implementação separada, apenas mais casos de teste, mesmo padrão já usado na US-02
- US3 não requer código de produção novo além da Phase 2 — a preservação é garantida pela FK corrigida; a task é o teste de confirmação end-to-end
