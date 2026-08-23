# Implementation Plan: Agregação Estatística de Repetições por Célula

**Branch**: `020a-agregacao-estatistica-por-celula` (git: `feature-US20a_20b_20c`) | **Date**: 2026-08-20 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/020a-agregacao-estatistica-por-celula/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Completa `AnalyticsService.calculate_statistics()` (já existente) com mediana e IQR, e reestrutura `BenchmarkExecutor.generate_results()` (endpoint `GET /benchmarks/{id}/resultados/`) para agregar latência **por célula** (modelo × perfil de hardware × prompt) em vez de misturar todas as execuções do benchmark num único bloco. A exclusão de cold start/warm-up (US-13b) e o p95 já existentes são preservados, só passam a ser calculados por célula. Média continua disponível, mas deixa de ser a única/primeira estatística de latência reportada — passa a acompanhar a mediana como secundária.

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: `statistics` (stdlib — já usado em `analytics_service.py` para `mean`/`stdev`; `statistics.median` e `statistics.quantiles` cobrem mediana/IQR sem dependência nova)

**Storage**: SQLite (dev) / PostgreSQL (prod) — sem migração; a feature é puramente de leitura/agregação sobre `Execution` já existente, nenhum campo novo

**Testing**: pytest + pytest-django (`Backend/tests/benchmarks/test_analytics_io.py` para `AnalyticsService`, `test_executor.py` para `generate_results`)

**Target Platform**: Servidor Linux/Windows local, via Django REST API

**Project Type**: Web service (backend Django) — **esta implementação toca só o backend**, mesmo escopo/diretriz já usada em `007-numero-execucoes-impar`

**Performance Goals**: N/A — agregação em memória sobre no máximo algumas centenas de execuções por benchmark (escala do projeto, não há requisito de alta escala)

**Constraints**: Não pode alterar a lógica de exclusão de cold start da US-13b (só reaplicá-la por célula); não pode remover/quebrar o uso existente de `calculate_statistics()` em `benchmark_comparison_service.py` (US-21) — mudança precisa ser aditiva/compatível, já que resolver a interação com US-21 ficou fora de escopo (spec.md, Clarifications); não pode tocar `frontend/`

**Scale/Scope**: Um serviço existente ganha 2 campos novos por célula (mediana, IQR) e um novo método de agrupamento; um endpoint existente muda a forma como expõe latência (de 1 bloco global para N blocos por célula)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Localidade Total dos Dados** — N/A, sem dados externos.
- **II. Testes Automatizados Obrigatórios no Core** — Aplica-se: `AnalyticsService`/`BenchmarkExecutor` são core. PASS planejado — testes cobrindo mediana/IQR por célula e a nova forma de `generate_results()`.
- **III. Logging Estruturado** — N/A: agregação estatística de dados já persistidos, não é um "evento de execução" novo a logar.
- **IV. Simulação Reproduzível via Docker + cgroups** — N/A.
- **V. Separação Estrita Backend/Frontend** — Reforçado: mudança de contrato do endpoint `resultados` é só backend; frontend consumirá quando alguém decidir integrar (fora de escopo aqui).
- **VI. Simplicidade e Entrega Incremental** — PASS: reaproveita `calculate_statistics()` já existente (estende, não reescreve), adiciona um método de agrupamento simples; não introduz abstração nova além do necessário.

Nenhuma violação a justificar — Complexity Tracking fica vazio.

**Re-check pós-Fase 1**: `data-model.md` e `contracts/resultados-por-celula.md` confirmam que a mudança fica inteiramente dentro do app `benchmarks` já existente, sem entidade nova, sem endpoint novo (só contrato de resposta estendido) e sem dependência externa. Gates permanecem PASS.

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

Web application (backend Django + frontend Next.js separados). **Esta implementação toca apenas `Backend/`** — nenhum arquivo em `frontend/` é criado ou modificado.

```text
Backend/
├── benchmarks/
│   ├── services/
│   │   ├── analytics_service.py     # calculate_statistics(): + mediana, + IQR
│   │   │                            # + novo: group_executions_by_cell()
│   │   └── benchmark_executor.py    # generate_results(): usa agregação por célula
│   └── views/
│       └── benchmark_viewset.py     # results(): docstring atualizada (US-19/205-207
│                                     # deixa de dizer "não inclui por célula")
└── tests/
    └── benchmarks/
        ├── test_analytics_io.py     # + testes de mediana/IQR e do agrupamento por célula
        └── test_executor.py         # + testes de generate_results() com múltiplas células
```

**Structure Decision**: Mudança contida no app Django `benchmarks` já existente — sem app/serviço novo. Toda a lógica nova de agrupamento vive em `AnalyticsService` (mantém a responsabilidade de estatística centralizada onde já estava); `BenchmarkExecutor.generate_results()` só passa a chamar esse agrupamento em vez de `calculate_statistics()` direto com a lista completa. `frontend/` fica fora do diff.

## Complexity Tracking

*Sem violações do Constitution Check — tabela não se aplica.*
