# Implementation Plan: Exportar Resultados em JSON

**Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (por decisão do usuário — mesmo padrão já usado nas demandas anteriores desta sessão, ver Assumptions abaixo) | **Date**: 2026-08-18 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/019-exportar-resultados-json/spec.md`

## Summary

Hoje não existe nenhuma forma de exportar os resultados de um benchmark (respostas geradas, métricas de latência/throughput, consumo de recursos) — só a configuração usada pode ser exportada (`POST /configuracoes/exportar/`, US-09), e o endpoint `GET /benchmarks/{id}/resultados/` só devolve estatísticas agregadas, não os dados por execução. Esta US adiciona um novo endpoint de leitura (`GET /benchmarks/{id}/exportar-resultados/`) que monta, sob demanda, um documento JSON estruturado combinando: (1) a configuração usada (reaproveitando o snapshot imutável já existente quando houver, ou reconstruindo ao vivo — FR-009); (2) a lista de perfis de hardware associados ao benchmark; (3) todas as execuções já persistidas, cada uma com seu perfil de hardware, resposta gerada, métricas de latência/throughput (`ollama_metrics.OllamaMetric`) e de consumo de recursos (`ollama_metrics.ResourceUsageSample`) quando disponíveis. Toda a lógica de montagem vive num serviço novo, `ResultsExportService`, seguindo o padrão de um serviço por responsabilidade já usado no app `benchmarks`. Nenhum model novo, nenhuma migration, nenhuma mudança de frontend (fora de escopo, US-26).

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack de todas as US anteriores do backend)

**Primary Dependencies**: Django REST Framework (já em uso, `@action` no `BenchmarkViewSet` existente) — nenhuma dependência nova.

**Storage**: SQLite (dev) — nenhuma migration nova. O documento de exportação é computado sob demanda a partir de dados já persistidos (`BenchmarkConfig`, `BenchmarkConfiguration`, `Execution`, `hardware_profiles.HardwareProfile`, `ollama_metrics.OllamaMetric`, `ollama_metrics.ResourceUsageSample`); nenhum resultado de exportação é persistido (spec.md, Key Entities — "não é uma nova tabela persistida").

**Testing**: pytest + pytest-django — testes novos em `Backend/tests/benchmarks/test_results_export_service.py` (lógica pura: montagem do documento, uso do snapshot vs. reconstrução ao vivo, execuções sem métricas ainda coletadas, benchmark sem execuções) e extensão de `Backend/tests/benchmarks/test_api.py` (contrato HTTP do endpoint `exportar-resultados/`: 200 com benchmark completo, 200 com benchmark vazio/parcial, 404).

**Target Platform**: Backend Django local — mesma dependência de nenhum serviço externo (Constitution, Princípio I).

**Project Type**: Web service REST (backend Django) — endpoint novo, mas reaproveitando o `BenchmarkViewSet` já existente (router já registrado em `benchmarks/urls.py`, nenhuma rota manual nova).

**Performance Goals**: N/A explícito — operação de leitura/agregação sobre dados já persistidos (dezenas/centenas de execuções por benchmark), sem chamada externa nem caminho crítico de execução de benchmark (spec.md, SC-001).

**Constraints**: Nenhuma migration nova; nenhuma alteração de schema em `BenchmarkConfig`/`Execution`/`BenchmarkConfiguration`/`ResourceUsageSample`/`OllamaMetric` — todos consultados como já existem hoje. A exportação é estritamente somente-leitura: nunca cria um `BenchmarkConfiguration` (snapshot) novo como efeito colateral (spec.md, FR-009).

**Scale/Scope**: Concentrado em `Backend/benchmarks/` — 1 serviço novo (`ResultsExportService`), 1 `@action` nova em `BenchmarkViewSet`, + testes. Nenhum app novo, nenhuma mudança em `ollama_metrics`/`hardware_profiles` (consultados como já existem).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa; lê apenas dados já persistidos localmente |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Testes novos planejados para o serviço (unitário) e para o contrato HTTP (integração) — ver Technical Context/Testing |
| III. Logging Estruturado | ✅ PASS | O novo action `exportar-resultados` loga a solicitação (id do benchmark) e o caso de não encontrado, seguindo o mesmo padrão `logger.warning`/`logger.info` já usado em `compare()` (US-21) |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS (N/A) | Esta US não roda nenhuma simulação nova — só lê e estrutura dados de execuções já simuladas/persistidas anteriormente, incluindo o perfil de hardware usado em cada uma (reforça reprodutibilidade, não a implementa de novo) |
| V. Separação Backend/Frontend | ✅ PASS | Endpoint REST novo com contrato documentado (`contracts/exportar-resultados.md`); nenhuma lógica de apresentação nesta US |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reaproveita `ConfigurationExporter.build_config_dict` (US-09) e o `benchmark.snapshot` já existente (US-08) em vez de reinventar a montagem de config; o serviço novo só adiciona a montagem de resultados, que não existia antes |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/019-exportar-resultados-json/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── exportar-resultados.md
└── tasks.md              ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Backend/
├── benchmarks/
│   ├── services/
│   │   ├── results_export_service.py  # NOVO — ResultsExportService.build_export_dict(benchmark)
│   │   └── __init__.py                # + export ResultsExportService
│   ├── views/
│   │   └── benchmark_viewset.py       # + @action(detail=True, url_path="exportar-resultados")
│   └── urls.py                        # inalterado — router já cobre actions novas do ViewSet
└── tests/
    └── benchmarks/
        ├── test_results_export_service.py  # NOVO
        └── test_api.py                     # + testes de contrato do endpoint exportar-resultados/
```

**Structure Decision**: Tudo dentro do app `benchmarks` já existente — é onde `BenchmarkConfig`/`BenchmarkConfiguration`/`Execution`/`BenchmarkViewSet` já vivem, e a exportação é uma operação de leitura sobre exatamente essas entidades, mais duas consultas pontuais a `ollama_metrics` (`OllamaMetric`, `ResourceUsageSample`) e `hardware_profiles` (`HardwareProfile`) — mesma direção de dependência já estabelecida desde a US-14/15/21 (`benchmarks` consulta esses apps, nunca o contrário).

## Complexity Tracking

*Sem violações de complexidade a justificar — seção vazia por não haver nada a registrar.*

## Assumptions

- Por decisão explícita do usuário (não uma recomendação deste plano), o trabalho desta US é feito na branch `feature-13b-Separar_Cold_Start_De_Warm_Inference`, já em uso para outras demandas — não é criada uma branch dedicada `019-...` para esta feature, embora o diretório de spec siga a numeração da US (`specs/019-exportar-resultados-json/`), consistente com a convenção já usada nas demais US do projeto.
