# Implementation Plan: Prompts Reutilizáveis (Biblioteca com Cópia por Benchmark)

**Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (por decisão do usuário — ver Assumptions do spec.md) | **Date**: 2026-08-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/006c-prompts-reutilizaveis/spec.md`

## Summary

Hoje `TextPrompt` pertence a exatamente um `BenchmarkConfig` (FK obrigatória, `on_delete=CASCADE`), criado sempre em conjunto na criação do benchmark, sem nenhum endpoint de edição. Esta mudança introduz uma **biblioteca de prompts** sempre editável/excluível (motivada pela tela de gerência de prompts do frontend) sem introduzir nenhum model novo: `TextPrompt.benchmark_config` passa a ser opcional — `None` identifica um prompt da biblioteca, preenchido identifica a **cópia** independente que um benchmark específico usa (mesmo papel de hoje, nunca editada). Ao criar um benchmark, cada prompt escolhido da biblioteca gera uma cópia própria (`clone_for_benchmark`, novo método), preservando o conteúdo original intacto mesmo que a entrada da biblioteca seja editada ou excluída depois. Uma FK auto-referente opcional (`source_prompt`, `on_delete=SET_NULL`) mantém rastreabilidade não-vinculante entre cópia e origem. Uma migration de dados faz backfill dos prompts já existentes pra biblioteca, sem mover nem alterar nenhuma linha atual. Novo endpoint `PromptViewSet` (`/api/v1/benchmarks/prompts/`) expõe CRUD completo sobre a biblioteca.

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack de todas as US do backend)

**Primary Dependencies**: Django ORM (herança multi-tabela já usada por `MultimodalPrompt`) + Django REST Framework (`ModelViewSet`, já em uso) — nenhuma dependência nova.

**Storage**: SQLite (dev) — 1 migration de schema (`TextPrompt.benchmark_config` vira nullable + campo novo `source_prompt`) e 1 migration de dados (`RunPython`, backfill 1-para-1 dos prompts existentes pra biblioteca). Nenhuma linha existente é removida ou movida — só linhas novas são inseridas e um campo novo (`source_prompt`) é preenchido nas linhas já existentes.

**Testing**: pytest + pytest-django — testes novos em `Backend/tests/benchmarks/test_prompt_library.py` (model: `clone_for_benchmark`, `unique_together` com `NULL`, `source_prompt` e `SET_NULL`) + extensão de `test_api.py` (contrato do `PromptViewSet` e do `BenchmarkSerializer.create()` estendido) + extensão de `test_core_services.py`/equivalente (`ConfigurationImporter` também persistindo na biblioteca) + teste dedicado da migration de dados.

**Target Platform**: Backend Django local — sem mudança de infraestrutura.

**Project Type**: Web service REST (backend Django) — 1 endpoint novo (`PromptViewSet`), 1 endpoint existente com contrato estendido (`POST /benchmarks/benchmarks/`, campo `id` opcional em cada item de `prompts`). Sem mudança de frontend nesta US (spec.md, Assumptions — a tela de gerência é a motivadora, mas sua UI fica fora do escopo aqui).

**Performance Goals**: N/A explícito — CRUD simples sobre uma tabela já pequena (prompts), sem caminho crítico de execução de benchmark.

**Constraints**: Nenhuma linha existente pode ser alterada/removida pela migration (FR-011/SC-004) — só inserção de linhas novas e preenchimento de um campo novo (`source_prompt`) nas linhas já existentes.

**Scale/Scope**: Concentrado em `Backend/benchmarks/` — 1 alteração de model (`TextPrompt`), 2 migrations, 1 view nova (`PromptViewSet`) + serializer, extensão de `BenchmarkSerializer`/`ConfigurationImporter`, + testes. Nenhum app novo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa; tudo é CRUD local sobre o banco já existente |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Testes novos planejados para o model (`clone_for_benchmark`, unicidade com NULL), a view (`PromptViewSet`), a extensão do `BenchmarkSerializer`, o `ConfigurationImporter`, e a migration de dados |
| III. Logging Estruturado | ✅ PASS | `PromptViewSet` (CRUD simples) não precisa de logging especial além do que o DRF já produz; a migration de dados (operação sensível, roda uma única vez) loga quantas entradas de biblioteca foram criadas no backfill via `print`/logger do próprio comando de migration, seguindo o padrão já usado em management commands do projeto (ex.: `seed_hardware_profiles`) |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS (N/A) | Esta US não toca a simulação/execução de benchmark — só o modelo de dados de prompts, consumido antes da execução começar |
| V. Separação Backend/Frontend | ✅ PASS | Endpoint REST novo com contrato documentado (`contracts/prompts-biblioteca.md`); nenhuma lógica de apresentação nesta US, mesmo sendo a tela de gerência a motivadora |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reaproveita `TextPrompt`/`MultimodalPrompt` existentes em vez de introduzir models paralelos (research.md, Decisão 1); a regra de unicidade por biblioteca "cai de graça" da semântica de `NULL` em `UNIQUE` (Decisão 3), sem código novo pra isso |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/006c-prompts-reutilizaveis/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── prompts-biblioteca.md
└── tasks.md              ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── benchmarks/
│   ├── models/
│   │   └── text_prompt_model.py        # benchmark_config nullable, + source_prompt, + clone_for_benchmark(), + is_library_prompt, + TextPromptQuerySet.library()
│   ├── migrations/
│   │   ├── 0008_textprompt_source_prompt_and_more.py   # NOVO — schema
│   │   └── 0009_backfill_prompt_library.py             # NOVO — dados (RunPython)
│   ├── serializers/
│   │   ├── prompt_serializer.py         # + campo `id` opcional (reuso)
│   │   └── benchmark_serializer.py      # create() passa a usar clone_for_benchmark / buscar por id
│   ├── services/
│   │   └── configuration_importer.py    # prompts importados também nascem na biblioteca
│   ├── views/
│   │   └── prompt_viewset.py            # NOVO — PromptViewSet
│   └── urls.py                          # + router.register(r"prompts", PromptViewSet, basename="prompt")
└── tests/
    └── benchmarks/
        ├── test_prompt_library.py       # NOVO
        ├── test_api.py                  # + testes de contrato do PromptViewSet e do create() estendido
        └── test_core_services.py        # + teste do ConfigurationImporter persistindo na biblioteca
```

**Structure Decision**: Tudo dentro do app `benchmarks` já existente — `TextPrompt`/`BenchmarkSerializer`/`ConfigurationImporter` já vivem lá, e a mudança é sobre exatamente essas peças. Nenhum app novo, nenhuma duplicação de estrutura de model (research.md, Decisão 1).

## Complexity Tracking

*Sem violações de complexidade a justificar — seção vazia por não haver nada a registrar.*
