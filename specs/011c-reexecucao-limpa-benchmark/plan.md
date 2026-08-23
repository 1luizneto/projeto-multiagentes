# Implementation Plan: Reexecução Limpa de Benchmark

**Branch**: `011c-reexecucao-limpa-benchmark` (git: `feature-US20a_20b_20c`) | **Date**: 2026-08-21 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/011c-reexecucao-limpa-benchmark/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Adiciona o conceito de "rodada" (`run_number`) a `Execution`, e `current_run_number` a `BenchmarkConfig`. `BenchmarkExecutor.prepare_executions()` incrementa `current_run_number` só quando já existem execuções anteriores (reexecução genuína — nunca na primeira execução), e a nova matriz é criada com esse `run_number`. Nada é apagado (FR-004/SC-004) — rodadas anteriores continuam no banco, só passam a ficar fora do escopo padrão. Um único ponto de acesso novo, `BenchmarkConfig.current_run_executions` (property), substitui toda leitura direta de `benchmark.executions` nos 5 serviços afetados (US-20a/resultados+progresso, US-20c/matriz, US-21/comparação, US-22/avaliação, US-18-19/exportação) — mudança centralizada, sem duplicar a lógica de filtro em cada um.

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: Nenhuma nova — só Django ORM (migração simples, 2 campos `PositiveIntegerField`).

**Storage**: SQLite (dev) / PostgreSQL (prod) — **com migração** (única feature desta sessão que precisa de uma): `Execution.run_number` e `BenchmarkConfig.current_run_number`, ambos `PositiveIntegerField(default=1)` — dados existentes viram implicitamente "rodada 1", sem migração de dados custom necessária.

**Testing**: pytest + pytest-django — `Backend/tests/benchmarks/test_executor.py` (`prepare_executions`/reexecução/progresso), `Backend/tests/benchmarks/test_model.py` (`current_run_executions`), e um teste de integração por serviço afetado (`test_quality_judge_service.py`, `test_comparative_matrix_service.py`, `test_benchmark_comparison_service.py`, `test_results_export_service.py`) confirmando que cada um ignora rodadas anteriores.

**Target Platform**: Servidor Linux/Windows local, via Django REST API

**Project Type**: Web service (backend Django) — **esta implementação toca só o backend**

**Performance Goals**: N/A — filtro adicional por `run_number` é um campo indexável simples, sem impacto de escala perceptível (mesma ordem de grandeza de execuções já existente por benchmark).

**Constraints**: NÃO pode apagar nenhuma execução/avaliação/amostra existente (FR-004/SC-004 — é o oposto do que uma versão mais simples faria); NÃO pode alterar o formato de resposta pública de nenhum endpoint já existente (só a fonte dos dados internos muda); NÃO pode tocar `frontend/`; NÃO pode adicionar dependência nova.

**Scale/Scope**: 1 migração (2 campos), 1 property nova em `BenchmarkConfig`, mudança em `prepare_executions()`, e troca de `benchmark(.executions| _a.executions| _b.executions)` por `.current_run_executions` em 5 arquivos de serviço já existentes (`benchmark_executor.py` — `get_progress`/`generate_results`, `comparative_matrix_service.py`, `quality_judge_service.py`, `results_export_service.py`, `benchmark_comparison_service.py`).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Localidade Total dos Dados** — N/A, mudança 100% local, sem chamada externa.
- **II. Testes Automatizados Obrigatórios no Core** — Aplica-se: todos os arquivos tocados são core (`benchmark_executor.py`, `comparative_matrix_service.py`, `quality_judge_service.py`, `results_export_service.py`, `benchmark_comparison_service.py`, model `BenchmarkConfig`/`Execution`). PASS planejado (TDD).
- **III. Logging Estruturado** — Reforçado: `prepare_executions()` já loga início/fim de execução (US-10/RNF-05); ao incrementar `current_run_number` numa reexecução, o log existente passa a incluir o número da rodada nova, pra facilitar auditoria de "quando" cada rodada começou.
- **IV. Simulação Reproduzível via Docker + cgroups** — N/A ao núcleo da mudança (não mexe em restrição de hardware); reforça reprodutibilidade no sentido de nunca mais misturar métricas de rodadas diferentes de um mesmo benchmark.
- **V. Separação Estrita Backend/Frontend** — Reforçado: nenhum contrato de API muda, `frontend/` fica fora do diff.
- **VI. Simplicidade e Entrega Incremental** — Tensão real reconhecida aqui: a Opção B (preservar rodadas, escolhida no `/speckit-clarify`) é objetivamente mais complexa do que apagar tudo (Opção A) — exige migração, campo novo, e tocar 5 serviços. Justificativa: foi uma escolha explícita do usuário (não apagar histórico é um requisito de negócio real, não especulação) — registrado em Complexity Tracking abaixo por transparência, mesmo sendo uma complexidade pedida, não uma que eu estou introduzindo por conta própria.

**Re-check pós-Fase 1**: `data-model.md` e `contracts/current-run-scoping.md` confirmam que a mudança fica inteira dentro do app `benchmarks` já existente (1 migração, sem app/endpoint novo). Gates permanecem PASS, com a ressalva de VI já registrada.

## Project Structure

### Documentation (this feature)

```text
specs/011c-reexecucao-limpa-benchmark/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md         # Phase 1 output (/speckit-plan command)
├── quickstart.md         # Phase 1 output (/speckit-plan command)
├── contracts/            # Phase 1 output (/speckit-plan command)
└── tasks.md              # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

Web application (backend Django + frontend Next.js separados). **Esta implementação toca apenas `Backend/`** — nenhum arquivo em `frontend/` é criado ou modificado.

```text
Backend/
├── benchmarks/
│   ├── models/
│   │   ├── benchmark_config.py         # + current_run_number, + current_run_executions (property)
│   │   └── execution.py                # + run_number
│   ├── migrations/
│   │   └── 00XX_...run_number...py     # NOVA migração (única desta feature)
│   └── services/
│       ├── benchmark_executor.py        # prepare_executions() incrementa run_number; get_progress()/generate_results() usam current_run_executions
│       ├── comparative_matrix_service.py # build_matrix() usa current_run_executions
│       ├── quality_judge_service.py      # _classify() usa current_run_executions
│       ├── results_export_service.py     # usa current_run_executions
│       └── benchmark_comparison_service.py # _validate/_compare_performance/_execution_ids usam current_run_executions
└── tests/
    └── benchmarks/
        ├── test_model.py                          # + testes de current_run_executions
        ├── test_executor.py                        # + testes de reexecução limpa, resume sem criar rodada, progresso por rodada
        ├── test_comparative_matrix_service.py       # + teste: ignora rodada anterior
        ├── test_quality_judge_service.py            # + teste: ignora rodada anterior
        ├── test_results_export_service.py           # + teste: ignora rodada anterior
        └── test_benchmark_comparison_service.py     # + teste: ignora rodada anterior
```

**Structure Decision**: `current_run_number` fica em `BenchmarkConfig` (não computado via `Max(run_number)` a cada leitura) — leitura O(1), atualizado só no único lugar que cria uma rodada nova (`prepare_executions()`). `current_run_executions` é uma `@property` em `BenchmarkConfig`, não um manager/queryset customizado em `Execution` — mantém a mudança num ponto só, sem introduzir um novo manager pra um caso de uso específico deste benchmark (Princípio VI). Todos os serviços afetados só trocam a fonte da queryset (`benchmark.executions` → `benchmark.current_run_executions`), sem mudar a lógica de agregação em si — por isso nenhum deles precisa reabrir a própria spec.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Migração + campo novo + mudança em 5 serviços (em vez de só apagar execuções antigas) | Requisito explícito do usuário no `/speckit-clarify`: nunca perder histórico de rodadas anteriores | Apagar tudo (Opção A) foi considerada e rejeitada explicitamente pelo usuário — perderia dados de avaliação/recurso de rodadas anteriores, o que ele não aceitou |
