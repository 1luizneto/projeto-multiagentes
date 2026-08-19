---

description: "Task list template for feature implementation"
---

# Tasks: Número Ímpar de Execuções por Benchmark

**Input**: Design documents from `/specs/007-numero-execucoes-impar/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Escopo**: Backend only (Django/DRF). Nenhuma task de frontend é gerada — User Story 3 (P3) é frontend e está fora do escopo desta implementação (ver spec.md, "Escopo desta implementação").

**Tests**: Incluídos. Justificativa: Constitution Principle II ("Testes Automatizados Obrigatórios no Core") exige cobertura de teste para código de model/serializer do core antes do merge; `plan.md` e `contracts/numero-execucoes-validation.md` já definem os casos a cobrir.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivo diferente, sem dependência de tasks incompletas)
- **[Story]**: A qual user story esta task pertence (US1, US2)
- Caminhos de arquivo exatos incluídos em cada descrição

## Path Conventions

Projeto web app (backend Django + frontend Next.js separados). Esta feature só toca `Backend/`:
- `Backend/benchmarks/models/benchmark_config.py`
- `Backend/benchmarks/serializers/benchmark_serializer.py`
- `Backend/tests/benchmarks/test_api.py`
- `Backend/tests/benchmarks/test_analytics_io.py`

---

## Phase 1: Setup

**Purpose**: Confirmar ambiente pronto — não há inicialização de projeto nova (código já existe).

- [X] T001 Confirmar branch `007-numero-execucoes-impar` / `feature-extra-Validar_Numero_Impar_Execucoes_Benchmark` ativa e dependências instaladas (`cd Backend && pip install -r requirements.txt`) — venv não existia, criado em `Backend/venv` (já coberto por `.gitignore`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Corrigir o `default` do campo antes de qualquer teste/validação de US1 — se o default continuar par (20), qualquer criação que omita `number_of_executions` herda 20 do model e seria imediatamente rejeitada pela validação nova (DRF aplica o default do model e depois roda `validate_<campo>` mesmo assim). Por isso isso bloqueia US1 e US2, não é opcional. Implementa o **FR-009** (spec.md).

**⚠️ CRITICAL**: Nenhuma task de US1/US2 deve começar antes desta fase estar completa.

- [X] T002 Alterar `default=20` → `default=21` no campo `number_of_executions` em `Backend/benchmarks/models/benchmark_config.py` — FR-009 (ver research.md item 3)
- [X] T003 Gerar a migration correspondente: `cd Backend && python manage.py makemigrations benchmarks` e confirmar com `python manage.py makemigrations --check --dry-run` que não sobra nenhuma mudança de model pendente (depends on T002) — gerada `benchmarks/migrations/0011_alter_benchmarkconfig_number_of_executions.py`, check limpo

**Checkpoint**: Default corrigido e versionado — US1 pode começar.

---

## Phase 3: User Story 1 - Bloquear criação de benchmark com número de execuções inválido (Priority: P1) 🎯 MVP

**Goal**: A API rejeita `POST /benchmarks/benchmarks/` quando `number_of_executions` é par ou menor que 5, com mensagem explicando o motivo; aceita normalmente quando é ímpar e ≥ 5.

**Independent Test**: Enviar `POST /benchmarks/benchmarks/` com `number_of_executions` par (ex. 4) ou ímpar <5 (ex. 3) e confirmar 400 com mensagem clara; enviar com valor ímpar ≥5 (ex. 5, 7, 21) e confirmar 201.

### Tests for User Story 1 ⚠️

> Escrever estes testes PRIMEIRO — devem falhar antes de T007 (não existe validação ainda).

- [X] T004 [US1] Teste: POST de criação com `number_of_executions=10` (par) retorna 400 com mensagem indicando que deve ser ímpar, em `Backend/tests/benchmarks/test_api.py`
- [X] T005 [US1] Teste: POST de criação com `number_of_executions=3` (ímpar, <5) retorna 400 com mensagem indicando mínimo de 5, em `Backend/tests/benchmarks/test_api.py`
- [X] T006 [US1] Teste: POST de criação com `number_of_executions` em `[5, 7, 21]` (ímpar, ≥5) retorna 201 e cria o benchmark normalmente, em `Backend/tests/benchmarks/test_api.py`

### Implementation for User Story 1

- [X] T007 [US1] Implementar `validate_number_of_executions(self, value)` em `Backend/benchmarks/serializers/benchmark_serializer.py` — rejeita par (mensagem "deve ser ímpar") e ímpar <5 (mensagem "mínimo é 5"), aceita ímpar ≥5 (depends on T004, T005, T006 existirem como testes falhando; depends on T002/T003)
- [X] T008 [US1] Rodar `cd Backend && python manage.py test benchmarks` (ou `pytest tests/benchmarks/test_api.py`) e confirmar que T004-T006 passam (depends on T007) — suíte completa rodada (`pytest tests/benchmarks/`): 182 passed, 3 failed pré-existentes (Docker indisponível no sandbox, não relacionado). Corrigida também uma regressão real encontrada em `test_hardware_profiles.py` (`_payload()` usava `number_of_executions=2`, incidental, ajustado pra `5`) — fora do escopo original de T008 mas necessário pra suíte ficar verde.

**Checkpoint**: User Story 1 completa e testável de forma independente — MVP alcançado.

---

## Phase 4: User Story 2 - Bloquear edição de benchmark existente com valor inválido (Priority: P2)

**Goal**: A mesma regra vale para `PATCH`/`PUT /benchmarks/benchmarks/{id}/`, mas sem impedir a edição de outros campos de um benchmark antigo cujo `number_of_executions` já é inválido, desde que esse campo não seja tocado na requisição.

**Independent Test**: `PATCH` alterando `number_of_executions` para um valor par num benchmark existente → 400. `PATCH` de um benchmark criado com valor inválido, alterando só outro campo (ex. `description`) sem tocar `number_of_executions` → 200.

### Tests for User Story 2 ⚠️

- [X] T009 [US2] Teste: `PATCH` alterando `number_of_executions` para `4` (par) num benchmark existente retorna 400 com a mesma mensagem da criação, em `Backend/tests/benchmarks/test_api.py`
- [X] T010 [US2] Teste: benchmark criado via fixture com `number_of_executions` inválido (ex. `2`, simulando dado anterior a esta regra) recebe `PATCH` alterando só outro campo (ex. `description`) e retorna 200 sem exigir correção do campo antigo, em `Backend/tests/benchmarks/test_api.py`

### Implementation for User Story 2

- [X] T011 [US2] Rodar T009-T010 contra o `validate_number_of_executions` de T007 (que já roda automaticamente em update, comportamento nativo do DRF) e confirmar que passam sem código adicional; se algum falhar (ex. por causa de como `BenchmarkSerializer.update()` trata `validated_data`), ajustar `Backend/benchmarks/serializers/benchmark_serializer.py` (depends on T007, T009, T010) — confirmado: ambos passaram de primeira, nenhum ajuste necessário em `benchmark_serializer.py`. Suíte completa: 184 passed, 3 pré-existentes (Docker) sem relação.

**Checkpoint**: User Stories 1 e 2 completas e funcionando juntas.

---

## Phase 5: User Story 3 - Orientar o usuário no formulário antes do envio (Priority: P3) — ⚠️ Fora de escopo

Nenhuma task gerada para esta fase. É comportamento de frontend (hint no campo + bloqueio client-side) explicitamente marcado como fora do escopo desta implementação em `spec.md` ("Escopo desta implementação") e confirmado pelo usuário (branch backend-only). Fica documentada na spec como referência para o time de frontend implementar separadamente.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Confirmar que a regra não vazou pra fora do escopo pretendido (FR-008) e validar o quickstart completo.

- [X] T012 [P] Teste de regressão (FR-008): confirmar que `ConfigurationImporter` (`Backend/benchmarks/services/configuration_importer.py`) continua aceitando `number_of_executions` par ou <5 vindo de um arquivo importado, sem erro — em `Backend/tests/benchmarks/test_analytics_io.py` (arquivo diferente das tasks anteriores; sem dependência de código incompleto, só precisa que T007 já exista para provar que a exceção realmente se sustenta)
- [X] T013 Rodar a validação completa de `quickstart.md`: suíte de testes completa (`cd Backend && python manage.py test benchmarks`), checagem de migration (`python manage.py makemigrations --check --dry-run`) e confirmação do novo default via shell (depends on T001-T012) — suíte `benchmarks/`: 185 passed, 3 pré-existentes (Docker); suíte completa do backend: 293 passed, 5 skipped, mesmos 3 pré-existentes; `makemigrations --check` limpo; default confirmado = 21

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências.
- **Foundational (Phase 2)**: Depende do Setup — BLOQUEIA US1 e US2 (ver justificativa na Phase 2).
- **User Story 1 (Phase 3)**: Depende do Foundational. Sem dependência de outra user story — é o MVP.
- **User Story 2 (Phase 4)**: Depende do Foundational e reaproveita a implementação de US1 (T007) — na prática precisa que T007 já exista, mas os testes de US2 (T009-T010) podem ser escritos em paralelo com os de US1.
- **User Story 3 (Phase 5)**: Sem tasks — fora de escopo.
- **Polish (Phase 6)**: Depende de US1 e US2 completas.

### Within Each User Story

- Testes escritos e falhando antes da implementação (T004-T006 antes de T007; T009-T010 antes de T011).
- Implementação antes de rodar a suíte completa.

### Parallel Opportunities

Feature pequena e concentrada em poucos arquivos compartilhados (`test_api.py`, `benchmark_serializer.py`) — pouco paralelismo real:

- T012 (Phase 6) pode rodar em paralelo com qualquer task de US1/US2 que não seja a implementação em si, por estar em `test_analytics_io.py` (arquivo diferente).
- Demais tasks têm dependência sequencial real (mesmo arquivo ou ordem TDD) e não devem ser marcadas `[P]`.

---

## Implementation Strategy

### MVP First (User Story 1 apenas)

1. Phase 1: Setup (T001)
2. Phase 2: Foundational (T002-T003) — CRÍTICO, bloqueia tudo
3. Phase 3: User Story 1 (T004-T008)
4. **PARAR e VALIDAR**: rodar os testes de T004-T006 isoladamente
5. Esse ponto já é um incremento demonstrável (regra de criação funcionando)

### Incremental Delivery

1. Setup + Foundational → base pronta
2. User Story 1 → testar isoladamente → MVP
3. User Story 2 → testar isoladamente → complementa US1
4. Polish (T012-T013) → confirma que nada vazou pro fluxo de importação e que o quickstart completo passa

User Story 3 fica de fora desta entrega (ver Phase 5).
