---
description: "Task list — Prompts Reutilizáveis (Biblioteca com Cópia por Benchmark)"
---

# Tasks: Prompts Reutilizáveis (Biblioteca com Cópia por Benchmark)

**Input**: Design documents from `specs/006c-prompts-reutilizaveis/`

**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/ ✅ | quickstart.md ✅

**Tests**: Incluídos — obrigatórios por constituição (Princípio II: Testes Automatizados no Core).
Seguir ciclo Red-Green-Refactor: escrever testes → confirmar falha → implementar → verde.

**Organization**: Tarefas agrupadas por user story (spec.md) para entrega e teste independentes.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Pode rodar em paralelo (arquivos diferentes, sem dependências pendentes)
- **[Story]**: US1 = Gerenciar a biblioteca livremente | US2 = Reaproveitar prompt da biblioteca num benchmark | US3 = Editar/excluir na biblioteca nunca afeta benchmarks já criados | US4 = Consultar a biblioteca
- Caminhos absolutos a partir de `Backend/`

## Path Conventions

- **App**: `Backend/benchmarks/` (models, serializers, services, views já existentes)
- **Tests**: `Backend/tests/benchmarks/`

---

## Phase 1: Foundational (Blocking Prerequisites)

**Purpose**: Mudança de schema compartilhada que TODAS as User Stories precisam — nenhuma delas pode ser implementada com `TextPrompt.benchmark_config` ainda obrigatório.

**⚠️ CRÍTICO**: Nenhuma US pode começar antes desta fase estar completa.

- [X] T001 Tornar `benchmark_config` opcional em `Backend/benchmarks/models/text_prompt_model.py`: `null=True, blank=True` no campo, e remover a checagem `if not self.benchmark_config_id: raise ValidationError(...)` de `clean()` (data-model.md)
- [X] T002 [P] Adicionar `source_prompt = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='copies')` em `TextPrompt` (`text_prompt_model.py`) (depende de T001 só por estar no mesmo arquivo — sem dependência lógica real)
- [X] T003 Adicionar `TextPromptQuerySet` (método `.library()` → `filter(benchmark_config__isnull=True)`) como `objects = TextPromptQuerySet.as_manager()`, e a propriedade `is_library_prompt` (`benchmark_config_id is None`) em `text_prompt_model.py` (depende de T001)
- [X] T004 Gerar migration de schema: `python manage.py makemigrations benchmarks` → `Backend/benchmarks/migrations/0008_textprompt_source_prompt_and_more.py` (depende de T001, T002, T003)
- [X] T005 Escrever migration de dados `Backend/benchmarks/migrations/0009_backfill_prompt_library.py` (`RunPython`): para cada `TextPrompt`/`MultimodalPrompt` existente, cria uma entrada de biblioteca equivalente (`benchmark_config=None`) e seta `source_prompt` da linha original apontando pra ela — sem alterar/remover nenhuma linha existente (data-model.md, "Migration de dados") (depende de T004)
- [X] T006 Aplicar as duas migrations localmente (`python manage.py migrate`) e rodar a suíte completa já existente (`pytest`) — checkpoint: zero regressão antes de começar qualquer US (depende de T005)

**Checkpoint**: Schema pronto (`benchmark_config` opcional, `source_prompt` existe, dados existentes migrados) — nenhuma US ainda tem comportamento novo, mas a base está pronta.

---

## Phase 2: User Story 1 — Gerenciar a biblioteca de prompts livremente (Priority: P1) 🎯 MVP

**Goal**: CRUD completo sobre prompts da biblioteca (criar/editar/excluir), sem nenhuma restrição — é o que sustenta a tela de gerência de prompts do frontend.

**Independent Test**: Criar um prompt via `POST /prompts/`; editá-lo via `PATCH`; excluí-lo via `DELETE` — nenhuma operação é bloqueada.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 1

- [X] T007 [P] [US1] Escrever testes de contrato do `PromptViewSet` em `Backend/tests/benchmarks/test_api.py`: `GET /prompts/` lista, `POST /prompts/` cria (texto e multimodal), `PATCH /prompts/{id}/` edita (texto e campos multimodais), `DELETE /prompts/{id}/` exclui — todos sem restrição
- [X] T008 [P] [US1] Escrever testes de model em `Backend/tests/benchmarks/test_prompt_library.py` (novo arquivo): criar `TextPrompt`/`MultimodalPrompt` com `benchmark_config=None` não levanta mais `ValidationError` (regressão do `clean()` antigo); `TextPrompt.objects.library()` retorna só entradas com `benchmark_config=None`; `is_library_prompt` correto nos dois casos

### Implementação para User Story 1

- [X] T009 [US1] Implementar `PromptSerializer.update()` em `Backend/benchmarks/serializers/prompt_serializer.py`: campos simples via `setattr`, campos multimodais (`image_base64`/`image_format`/`can_be_skipped`) aplicados em `instance.multimodalprompt` quando `hasattr(instance, "multimodalprompt")`, mesmo padrão já usado em `to_representation`/`create()` do `BenchmarkSerializer` (depende de T008 falhando)
- [X] T010 [US1] Implementar `PromptViewSet` (`ModelViewSet`) em `Backend/benchmarks/views/prompt_viewset.py`: `queryset = TextPrompt.objects.library()`, `serializer_class = PromptSerializer` (depende de T003, T009)
- [X] T011 [US1] Registrar `router.register(r"prompts", PromptViewSet, basename="prompt")` em `Backend/benchmarks/urls.py`; confirmar T007/T008 passam (depende de T010)

**Checkpoint**: User Story 1 totalmente funcional e testável de forma independente — biblioteca com CRUD completo, sem depender de nenhuma outra US.
Rodar: `pytest Backend/tests/benchmarks/test_prompt_library.py Backend/tests/benchmarks/test_api.py -v -k prompt`

---

## Phase 3: User Story 2 — Reaproveitar um prompt da biblioteca ao montar um benchmark (Priority: P1)

**Goal**: Ao criar um benchmark, cada prompt escolhido da biblioteca (por `id`) gera uma cópia própria do benchmark; criar um prompt novo inline continua funcionando, mas agora também persiste na biblioteca.

**Independent Test**: Criar um prompt na biblioteca; criar um benchmark referenciando esse `id` em `prompts`; verificar que o benchmark tem sua própria cópia (id diferente, mesmo conteúdo).

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham antes de implementar**

### Testes para User Story 2

- [X] T012 [P] [US2] Escrever testes de `TextPrompt.clone_for_benchmark(benchmark)` em `test_prompt_library.py`: cópia textual e multimodal, `source_prompt` apontando pro original, `id` diferente, mesmo conteúdo, `benchmark_config` da cópia preenchido
- [X] T013 [P] [US2] Escrever testes de contrato em `test_api.py`: `POST /benchmarks/benchmarks/` com um item de `prompts` contendo `{"id": "<uuid>"}` cria uma cópia do prompt da biblioteca referenciado; item sem `id` continua criando prompt novo (comportamento atual) **e** esse prompt novo passa a aparecer em `GET /prompts/` (FR-008); `id` inexistente retorna `400`
- [X] T014 [P] [US2] Escrever teste do `ConfigurationImporter` em `Backend/tests/benchmarks/test_analytics_io.py` (`TestConfigurationImporter`): prompts de um manifesto importado passam a existir na biblioteca (`TextPrompt.objects.library()`), além de na cópia do benchmark importado

### Implementação para User Story 2

- [X] T015 [US2] Implementar `TextPrompt.clone_for_benchmark(self, benchmark) -> TextPrompt` em `text_prompt_model.py`: cria `MultimodalPrompt`/`TextPrompt` novo com `benchmark_config=benchmark`, `source_prompt=self`, copiando os campos (via `hasattr(self, "multimodalprompt")`, mesmo padrão de `PromptSerializer`/`configuration_exporter.py`) (depende de T012 falhando, T002)
- [X] T016 [US2] Adicionar campo `id` opcional (não obrigatório, aceito na entrada) em `PromptSerializer` (`prompt_serializer.py`)
- [X] T017 [US2] Atualizar `BenchmarkSerializer.create()` (`benchmark_serializer.py`): para cada item de `prompts`, se `id` presente → busca na biblioteca (`TextPrompt.objects.library()`) e chama `clone_for_benchmark`, levantando `serializers.ValidationError` se não encontrado; se ausente → cria o prompt novo primeiro na biblioteca (`benchmark_config=None`) e depois clona pro benchmark, em vez de criar direto com `benchmark_config=benchmark` (depende de T013 falhando, T015, T016)
- [X] T018 [US2] Atualizar `ConfigurationImporter._process_import` (`configuration_importer.py`) pra seguir a mesma regra de T017 (cria na biblioteca primeiro, depois clona) em vez de `TextPrompt.objects.create(benchmark_config=benchmark, ...)` direto; confirmar T012/T013/T014 passam (depende de T014 falhando, T015)

**Checkpoint**: User Stories 1 e 2 funcionam de forma independente — biblioteca com CRUD **e** reuso na criação de benchmark (via API e via import).

---

## Phase 4: User Story 3 — Editar/excluir um prompt na biblioteca nunca afeta benchmarks que já o usaram (Priority: P1)

**Goal**: Confirmar, de ponta a ponta, a garantia de integridade que torna a User Story 1 segura de usar livremente.

**Independent Test**: Criar prompt → usar num benchmark → editar o prompt na biblioteca → benchmark continua com o conteúdo antigo. Excluir o prompt na biblioteca → benchmark continua funcionando.

> **⚠️ ESCREVER TESTES PRIMEIRO — confirmar que falham (ou passam por acidente, o que já seria um sinal) antes de aceitar como concluído**

### Testes para User Story 3

- [X] T019 [P] [US3] Escrever testes em `test_prompt_library.py`: editar um prompt da biblioteca depois de `clone_for_benchmark` não altera a cópia; excluir o prompt da biblioteca depois de clonado não apaga a cópia e `source_prompt` da cópia vira `None` (`SET_NULL`); repetir para multimodal
- [X] T020 [P] [US3] Escrever teste de contrato de ponta a ponta em `test_api.py`: `POST /prompts/` → `POST /benchmarks/benchmarks/` (referenciando o `id`) → `PATCH /prompts/{id}/` → `GET /benchmarks/benchmarks/{id}/` confirma prompt do benchmark inalterado → `DELETE /prompts/{id}/` → `GET /benchmarks/benchmarks/{id}/` confirma benchmark ainda funcional

### Implementação para User Story 3

- [X] T021 [US3] Nenhuma implementação nova esperada — a proteção é estrutural (research.md, Decisão 8: `PromptViewSet` só enxerga `benchmark_config__isnull=True`; cópias são linhas de banco independentes desde `clone_for_benchmark`, T015). Rodar T019/T020 e, se algo falhar, é regressão a corrigir nas tasks anteriores, não uma feature nova a construir (depende de T017, T019, T020)

**Checkpoint**: User Stories 1, 2 e 3 funcionam de forma independente — a garantia central da mudança (biblioteca livre + benchmarks antigos protegidos) está confirmada por teste automatizado, não só por argumento de design.

---

## Phase 5: User Story 4 — Consultar a biblioteca de prompts disponíveis (Priority: P2)

**Goal**: Listar/buscar todos os prompts da biblioteca, incluindo os já usados por algum benchmark e os que vieram do backfill de dados pré-existentes.

**Independent Test**: Com prompts usados e não usados na biblioteca, `GET /prompts/` retorna todos, sem distinção obrigatória de estado.

### Testes para User Story 4

- [X] T022 [P] [US4] Escrever teste em `test_api.py`: `GET /prompts/` inclui prompts já usados por benchmarks (criados via T013) e prompts pré-existentes (resultado do backfill de T005 — usar um `TextPrompt` de fixture criado antes da migration rodar, ou validar contra os dados gerados por T005 no ambiente de teste)

### Implementação para User Story 4

- [X] T023 [US4] Nenhuma implementação nova esperada — `GET /prompts/` já é a ação `list` padrão do `PromptViewSet` (T010); confirmar T022 passa (depende de T010, T022)

**Checkpoint**: Todas as 4 User Stories completas e independentemente testáveis.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validação final, regressão, quickstart.

- [X] T024 [P] Rodar a suíte desta US: `cd Backend && .\.venv\Scripts\pytest tests/benchmarks/test_prompt_library.py tests/benchmarks/test_api.py tests/benchmarks/test_analytics_io.py -v`
- [X] T025 Rodar a suíte completa do backend (regressão): `cd Backend && .\.venv\Scripts\pytest -q`
- [X] T026 Validar os 6 cenários de `specs/006c-prompts-reutilizaveis/quickstart.md` manualmente (curl)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: Sem dependências — iniciar imediatamente. BLOQUEIA todas as US (schema precisa existir).
- **US1 (Phase 2)**: Depende de Phase 1 completa
- **US2 (Phase 3)**: Depende de Phase 1 completa. Não depende de US1 em dado, mas `PromptSerializer` (T016) é o mesmo arquivo tocado por T009 (US1) — coordenar merge se em paralelo.
- **US3 (Phase 4)**: Depende de US2 (T017) já estar pronta — precisa que `clone_for_benchmark` esteja de fato integrado na criação de benchmark pra ter o que testar de ponta a ponta.
- **US4 (Phase 5)**: Depende de US1 (T010, a view já existe) e de T005 (backfill, pra ter dado pré-existente pra listar)
- **Polish (Phase 6)**: Depende de todas as US desejadas estarem completas

### User Story Dependencies

- **US1 (P1)**: Pode começar após Phase 1 — sem dependência de outras US
- **US2 (P1)**: Pode começar após Phase 1 — independente de US1 em termos de dado, mas toca o mesmo `prompt_serializer.py`
- **US3 (P1)**: Depende de US2 estar pronta (é uma verificação de ponta a ponta sobre o mecanismo que US2 constrói)
- **US4 (P2)**: Depende de US1 (a view) estar pronta

### Within Each User Story

- Testes escritos e **falhando** antes da implementação (Red-Green-Refactor)
- Model (campo/método) → serializer → view/integração → confirmação do teste de contrato

### Parallel Opportunities

- T002/T003 (Foundational) podem ser escritos em paralelo com T001 sendo revisado (mesmo arquivo, mas mudanças independentes)
- T007/T008 (US1), T012/T013/T014 (US2), T019/T020 (US3), T022 (US4) — todos os testes de uma mesma US, arquivos/blocos independentes
- T024 e T026 (Polish) são independentes entre si

---

## Parallel Example: User Story 2

```bash
# Escrever os testes de US2 em paralelo (arquivos diferentes):
Task: T012 — test_prompt_library.py (clone_for_benchmark)
Task: T013 — test_api.py (contrato BenchmarkSerializer com id)
Task: T014 — test_analytics_io.py (ConfigurationImporter)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Completar Phase 1: Foundational
2. Completar Phase 2: User Story 1
3. **PARAR e VALIDAR**: `pytest Backend/tests/benchmarks/test_prompt_library.py Backend/tests/benchmarks/test_api.py -v -k prompt` + quickstart Cenário 1
4. Demo: criar/editar/excluir um prompt na biblioteca via curl — já é o suficiente pra destravar a tela de gerência do frontend

### Incremental Delivery

1. Foundational → schema pronto, dados existentes migrados
2. US1 → biblioteca com CRUD livre → checkpoint (MVP! já resolve a motivação original — a tela de gerência)
3. US2 → reuso na criação de benchmark (API + import) → checkpoint
4. US3 → garantia de integridade confirmada por teste → checkpoint
5. US4 → listagem/busca → checkpoint final
6. Polish → suíte completa verde, quickstart validado

---

## Notes

- `[P]` = arquivos diferentes (ou blocos claramente independentes do mesmo arquivo de teste), sem dependências pendentes
- Testes DEVEM falhar antes da implementação (Red-Green-Refactor — Princípio II da constituição)
- Duas migrations nesta US: `0008` (schema) e `0009` (dados, `RunPython`) — a segunda só insere linhas novas e preenche `source_prompt` nas existentes, nunca remove/move dado (spec.md FR-011, SC-004)
- `prompt_serializer.py` é tocado tanto por US1 (T009, `update()`) quanto por US2 (T016, campo `id`) — coordenar merge se trabalhado em paralelo
- Commit recomendado após cada checkpoint de US (T006 Foundational, T011 US1, T018 US2, T021 US3, T023 US4)
