# Implementation Plan: Comparar Benchmarks Distintos

**Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (por decisão do usuário — ver Assumptions abaixo) | **Date**: 2026-08-17 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/021-comparar-benchmarks-distintos/spec.md`

## Summary

Hoje não existe nenhuma forma de comparar dois benchmarks salvos entre si — cada um só pode ser consultado isoladamente via `GET /benchmarks/{id}/resultados/`. Esta US adiciona um novo endpoint de leitura (`GET /benchmarks/comparar/?benchmark_a=&benchmark_b=`) que retorna, para o par de benchmarks informado: (1) métricas de desempenho já agregadas hoje (latência/throughput/taxa de sucesso, via `AnalyticsService.calculate_statistics`) lado a lado, com indicação de qual lado foi mais favorável em cada uma; (2) métricas de consumo de recursos (RAM/CPU/clock/temperatura) e um indicador simplificado de qualidade de resposta, agregadas por benchmark pela primeira vez (dois métodos novos em `AnalyticsService`, já que hoje esses dados só existem por execução individual); (3) diferenças de configuração entre os dois benchmarks (modelos, perfis de hardware, N, parâmetros de geração, timeout), sinalizadas explicitamente — inclusive quando não há nenhuma diferença. Toda a lógica de orquestração/validação/diff vive num serviço novo, `BenchmarkComparisonService`, seguindo o padrão de um serviço por responsabilidade já usado no app `benchmarks`. Nenhum model novo, nenhuma migration, nenhuma mudança de frontend (fora de escopo, US-26).

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack de todas as US anteriores do backend)

**Primary Dependencies**: Django REST Framework (já em uso, `@action` no `BenchmarkViewSet` existente) — nenhuma dependência nova.

**Storage**: SQLite (dev) — nenhuma migration nova. A comparação é computada sob demanda a partir de dados já persistidos (`BenchmarkConfig`, `Execution`, `ollama_metrics.OllamaMetric`, `ollama_metrics.ResourceUsageSample`); nenhum resultado de comparação é persistido (spec.md, Key Entities).

**Testing**: pytest + pytest-django — testes novos em `Backend/tests/benchmarks/test_benchmark_comparison_service.py` (lógica pura: métricas favoráveis, empate, diff de config, ausência de dado de recurso/qualidade) e extensão de `Backend/tests/benchmarks/test_api.py` (contrato HTTP do endpoint `comparar/`: 200, 400 × 3 motivos, 404).

**Target Platform**: Backend Django local — mesma dependência de nenhum serviço externo (Constitution, Princípio I).

**Project Type**: Web service REST (backend Django) — endpoint novo, mas reaproveitando o `BenchmarkViewSet` já existente (router já registrado em `benchmarks/urls.py`, nenhuma rota manual nova). Sem mudança de frontend nesta US (spec.md, Assumptions — UI fica pra US-26/EP-06).

**Performance Goals**: N/A explícito — operação de leitura/agregação sobre dados já persistidos (dezenas/centenas de execuções por benchmark), sem chamada externa nem caminho crítico de execução de benchmark.

**Constraints**: Nenhuma migration nova; nenhuma alteração de schema em `BenchmarkConfig`/`Execution`/`ResourceUsageSample`/`OllamaMetric` — todos consultados como já existem hoje (research.md, Decisão 2).

**Scale/Scope**: Concentrado em `Backend/benchmarks/` — 1 serviço novo (`BenchmarkComparisonService`), 2 métodos novos em `AnalyticsService` já existente, 1 `@action` nova em `BenchmarkViewSet`, + testes. Nenhum app novo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa; lê apenas dados já persistidos localmente |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Testes novos planejados para o serviço (unitário) e para o contrato HTTP (integração) — ver Technical Context/Testing |
| III. Logging Estruturado | ✅ PASS | O novo action `comparar` loga a solicitação (ids dos dois benchmarks) e rejeições (mesmo id, não encontrado, sem dados), seguindo o mesmo padrão `logger.warning`/`logger.info` já usado em `benchmark_executor.py` |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS (N/A) | Esta US não roda nenhuma simulação nova — só lê agregados de execuções já simuladas/persistidas anteriormente |
| V. Separação Backend/Frontend | ✅ PASS | Endpoint REST novo com contrato documentado (`contracts/comparar-benchmarks.md`); nenhuma lógica de apresentação nesta US |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reaproveita `AnalyticsService.calculate_statistics`/`analyze_response_quality` já existentes; a agregação nova (recursos/qualidade) é a mínima necessária para atender FR-005a/b, documentada como proxy simplificado deliberado (não é a US-22 completa) — ver research.md, Decisão 2 |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/021-comparar-benchmarks-distintos/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── comparar-benchmarks.md
└── tasks.md              ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── benchmarks/
│   ├── services/
│   │   ├── analytics_service.py           # + aggregate_resource_usage, aggregate_response_quality (novos métodos)
│   │   └── benchmark_comparison_service.py # NOVO — BenchmarkComparisonService.compare(benchmark_a, benchmark_b)
│   ├── views/
│   │   └── benchmark_viewset.py            # + @action(detail=False, url_path="comparar")
│   └── urls.py                             # inalterado — router já cobre actions novas do ViewSet
└── tests/
    └── benchmarks/
        ├── test_benchmark_comparison_service.py  # NOVO
        └── test_api.py                           # + testes de contrato do endpoint comparar/
```

**Structure Decision**: Tudo dentro do app `benchmarks` já existente — é onde `BenchmarkConfig`/`Execution`/`AnalyticsService`/`BenchmarkViewSet` já vivem, e a comparação é uma operação sobre exatamente essas entidades. `ollama_metrics` (dono de `ResourceUsageSample`) não precisa de nenhuma mudança — é consultado a partir de `benchmarks`, na mesma direção de dependência já estabelecida desde a US-14/15 (`benchmark_executor.py` já importa `ollama_metrics.services`).

## Complexity Tracking

*Sem violações de complexidade a justificar — seção vazia por não haver nada a registrar.*

## Assumptions

- Por decisão explícita do usuário (não uma recomendação deste plano), o trabalho desta US é feito na branch `feature-13b-Separar_Cold_Start_De_Warm_Inference`, já em uso para outro assunto (US-13b) — não é criada uma branch dedicada `021-...` para esta feature, embora o diretório de spec siga a numeração da US (`specs/021-comparar-benchmarks-distintos/`), consistente com a convenção já usada nas demais US do projeto (pasta numerada pela US, não pela ordem sequencial de criação).
