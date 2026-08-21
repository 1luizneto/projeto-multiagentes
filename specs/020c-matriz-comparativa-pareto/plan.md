# Implementation Plan: Matriz Comparativa e Fronteira de Pareto (Dados)

**Branch**: `020c-matriz-comparativa-pareto` (git: `feature-US20a_20b_20c`) | **Date**: 2026-08-21 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/020c-matriz-comparativa-pareto/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Novo serviço `ComparativeMatrixService.build_matrix(benchmark)` e uma nova ação `GET .../{id}/matriz-comparativa/` em `BenchmarkViewSet`: agrupa as execuções do benchmark por combinação modelo × perfil (agregando todos os prompts/repetições — grouping novo, mais amplo do que a "célula" de US-20a), calcula latência mediana (`AnalyticsService.calculate_statistics`), qualidade média (`ResponseEvaluation.latest_per_execution`) e RAM pico (`AnalyticsService.aggregate_resource_usage`) por combinação, e sinaliza quais combinações são Pareto-ótimas (dominância estrita multiobjetivo, 2 ou 3 eixos conforme disponibilidade de qualidade no benchmark — `/speckit-clarify`). Combinações sem nenhuma execução `COMPLETED` aparecem com status `sem_dados`, fora do cálculo de Pareto. Puramente leitura — nenhuma entidade nova, nenhum dado persistido.

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: Nenhuma nova — reaproveita `AnalyticsService`/`ResponseEvaluation` já existentes; dominância de Pareto é lógica simples de comparação (sem scipy/numpy, mesmo padrão de simplicidade da 020b).

**Storage**: SQLite (dev) / PostgreSQL (prod) — sem migração; tudo computado sob demanda a partir de `Execution`, `ResponseEvaluation` e `ResourceUsageSample` já existentes.

**Testing**: pytest + pytest-django (`Backend/tests/benchmarks/test_comparative_matrix_service.py` para o serviço, `Backend/tests/benchmarks/test_api.py` para o contrato HTTP da nova ação)

**Target Platform**: Servidor Linux/Windows local, via Django REST API

**Project Type**: Web service (backend Django) — **esta implementação toca só o backend**, decisão de escopo registrada no spec.md (a parte de visualização/gráfico da US-20c do backlog fica com o frontend)

**Performance Goals**: N/A — cálculo em memória sobre no máximo dezenas de combinações modelo × perfil por benchmark (limite de 3 modelos × perfis cadastrados, escala do projeto)

**Constraints**: NÃO gera/renderiza/exporta nenhum gráfico ou imagem (FR-009 — fora de escopo, frontend); NÃO adiciona dependência nova (Princípio VI); NÃO toca `frontend/`; NÃO altera nenhum endpoint/serviço já existente (US-20a/US-21/US-22 permanecem intactos — esta é uma leitura adicional sobre os mesmos dados)

**Scale/Scope**: Um serviço novo (`ComparativeMatrixService`), um helper novo de agrupamento em `AnalyticsService`, uma ação nova em `BenchmarkViewSet`; nenhuma entidade nova, nenhuma migração

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Localidade Total dos Dados** — N/A, cálculo 100% local sobre dados já persistidos, sem chamada externa.
- **II. Testes Automatizados Obrigatórios no Core** — Aplica-se: `ComparativeMatrixService`/`AnalyticsService` são core. PASS planejado (TDD).
- **III. Logging Estruturado** — N/A: consulta de leitura sob demanda, não é "evento de execução/simulação" (mesmo tratamento já dado a `.../resultados/` e `.../comparar/`).
- **IV. Simulação Reproduzível via Docker + cgroups** — N/A.
- **V. Separação Estrita Backend/Frontend** — Reforçado: é o ponto central da decisão de escopo desta feature — só dados via API, renderização fica 100% com o frontend.
- **VI. Simplicidade e Entrega Incremental** — PASS: dominância de Pareto é comparação direta (sem biblioteca de otimização), reaproveita `AnalyticsService`/`ResponseEvaluation` já existentes ao máximo.

Nenhuma violação a justificar — Complexity Tracking fica vazio.

**Re-check pós-Fase 1**: `data-model.md` e `contracts/matriz-comparativa.md` confirmam que a mudança fica inteiramente dentro do app `benchmarks` já existente, sem entidade nova, sem migração, sem dependência externa nova. Gates permanecem PASS.

## Project Structure

### Documentation (this feature)

```text
specs/020c-matriz-comparativa-pareto/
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
│   ├── services/
│   │   ├── analytics_service.py             # + group_executions_by_model_hardware()
│   │   └── comparative_matrix_service.py    # NOVO: build_matrix() + cálculo de Pareto
│   └── views/
│       └── benchmark_viewset.py             # + ação matriz-comparativa (GET)
└── tests/
    └── benchmarks/
        ├── test_analytics_io.py              # + testes de group_executions_by_model_hardware
        ├── test_comparative_matrix_service.py # NOVO: testes do serviço (matriz + Pareto)
        └── test_api.py                        # + testes do contrato HTTP da nova ação
```

**Structure Decision**: `ComparativeMatrixService` é um serviço novo (mesmo padrão de `BenchmarkComparisonService`), não um método a mais em `AnalyticsService` — a lógica de dominância de Pareto é específica desta feature, não uma estatística genérica reaproveitável por outras. Só o agrupamento por modelo × perfil (`group_executions_by_model_hardware`) entra em `AnalyticsService`, ao lado de `group_executions_by_cell` já existente, por ser um helper de agrupamento no mesmo espírito. Sem app/serviço genérico novo, sem endpoint fora de `BenchmarkViewSet`. `frontend/` fica fora do diff.

## Complexity Tracking

*Sem violações do Constitution Check — tabela não se aplica.*
