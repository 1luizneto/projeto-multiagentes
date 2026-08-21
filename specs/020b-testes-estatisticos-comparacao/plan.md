# Implementation Plan: Testes Estatísticos de Comparação entre Benchmarks

**Branch**: `020b-testes-estatisticos-comparacao` (git: `feature-US20a_20b_20c`) | **Date**: 2026-08-20 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/020b-testes-estatisticos-comparacao/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Adiciona um teste estatístico não-paramétrico (Mann-Whitney U) comparando as amostras de latência warm de dois benchmarks em `BenchmarkComparisonService._compare_performance()` (US-21), com estatística, p-valor, tamanho de efeito (correlação rank-biserial) e uma descrição em termos práticos ("1.8× mais rápido na mediana") quando a diferença for significativa. Campo novo e aditivo (`latency_statistical_test`) — não altera `favorable` nem nenhum campo já existente (decisão de `/speckit-clarify`). Implementado com stdlib (`math`/`statistics`), sem dependência nova.

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: Nenhuma nova. Mann-Whitney U (com aproximação normal pro p-valor) é implementável inteiramente com `statistics`/`math.erf` da stdlib — sem precisar de `scipy`/`numpy` (ver research.md item 1).

**Storage**: SQLite (dev) / PostgreSQL (prod) — sem migração; resultado é computado sob demanda, mesmo padrão das demais métricas de `BenchmarkComparisonService`, nada persistido.

**Testing**: pytest + pytest-django (`Backend/tests/benchmarks/test_analytics_io.py` para o teste estatístico em si, `test_benchmark_comparison_service.py` para a integração em `_compare_performance`)

**Target Platform**: Servidor Linux/Windows local, via Django REST API

**Project Type**: Web service (backend Django) — **esta implementação toca só o backend**, mesmo escopo/diretriz das duas features anteriores

**Performance Goals**: N/A — cálculo estatístico em memória sobre no máximo algumas centenas de execuções por lado, escala do projeto

**Constraints**: NÃO pode alterar o cálculo/comportamento de `favorable` nos campos de latência já existentes (decisão de `/speckit-clarify`, FR-007); NÃO pode adicionar dependência pesada (scipy/numpy) sem justificativa forte — stdlib já resolve (Princípio VI, YAGNI); NÃO pode tocar `frontend/`

**Scale/Scope**: Um método novo (teste estatístico) num serviço existente + uma chamada nova dentro de `_compare_performance()`; nenhuma entidade nova, nenhum endpoint novo

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Localidade Total dos Dados** — N/A, cálculo local, sem chamada externa.
- **II. Testes Automatizados Obrigatórios no Core** — Aplica-se: `BenchmarkComparisonService`/`AnalyticsService` são core. PASS planejado.
- **III. Logging Estruturado** — N/A: cálculo estatístico sob demanda, não é "evento de execução/simulação".
- **IV. Simulação Reproduzível via Docker + cgroups** — N/A.
- **V. Separação Estrita Backend/Frontend** — Reforçado: campo novo aditivo na API, frontend decide depois como exibir (fora de escopo aqui).
- **VI. Simplicidade e Entrega Incremental** — PASS, e é o ponto central desta decisão técnica: implementação via stdlib evita adicionar scipy/numpy só para um teste estatístico, quando a aproximação normal (padrão da área para amostras não-minúsculas) já é suficiente e testável.

Nenhuma violação a justificar — Complexity Tracking fica vazio.

**Re-check pós-Fase 1**: `data-model.md` e `contracts/latency-statistical-test.md` confirmam que a mudança fica inteiramente dentro do app `benchmarks` já existente, sem entidade nova, sem endpoint novo (só campo aditivo) e sem dependência externa nova. Gates permanecem PASS.

## Project Structure

### Documentation (this feature)

```text
specs/020b-testes-estatisticos-comparacao/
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
│   └── services/
│       ├── analytics_service.py           # + mann_whitney_u() (estatística, p-valor, tamanho de efeito)
│       └── benchmark_comparison_service.py # _compare_performance(): + latency_statistical_test
└── tests/
    └── benchmarks/
        ├── test_analytics_io.py             # + testes de mann_whitney_u()
        └── test_benchmark_comparison_service.py  # + testes de latency_statistical_test em _compare_performance
```

**Structure Decision**: `mann_whitney_u()` entra em `AnalyticsService` — já é a classe de utilitários estatísticos do projeto (`calculate_mean_time`, `calculate_standard_deviation`, `calculate_confidence_interval`). `BenchmarkComparisonService._compare_performance()` só passa a chamar esse método novo com as duas amostras de latência warm e monta a descrição em termos práticos. Sem app/serviço novo, sem endpoint novo. `frontend/` fica fora do diff.

## Complexity Tracking

*Sem violações do Constitution Check — tabela não se aplica.*
