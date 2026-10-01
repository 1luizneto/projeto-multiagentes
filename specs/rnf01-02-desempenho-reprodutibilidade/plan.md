# Implementation Plan: Desempenho do Orquestrador e Reprodutibilidade dos Resultados (RNF-01 e RNF-02)

**Branch**: `feature-RNF_01_02` | **Date**: 2026-09-08 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/rnf01-02-desempenho-reprodutibilidade/spec.md`

## Summary

Duas garantias de qualidade científica do framework, hoje ausentes: (1) medir e expor o overhead de CPU/memória do próprio processo orquestrador por célula de execução, comparado ao orçamento do perfil de hardware daquela célula, sinalizando quando ultrapassa um limiar aceitável (RNF-01); (2) registrar, por rodada de execução (`run_number`), as versões de Docker e Ollama em uso — somadas às versões de modelo já capturadas — e oferecer uma verificação de reprodutibilidade entre duas rodadas do mesmo benchmark, reaproveitando o teste estatístico não-paramétrico já existente (US-20b) para decidir se as latências são estatisticamente equivalentes (RNF-02).

Abordagem técnica: nenhuma dependência nova. Reaproveita os pontos de instrumentação já existentes em `BenchmarkExecutor` (`_process_task`, `_run_profile_cells`, `execute_all`), o padrão de amostragem já validado pela US-15 (`ResourceSampler`/`medir_recursos_durante`), o mecanismo de rodadas da 011c (`run_number`/`current_run_number`) e a infraestrutura estatística stdlib de US-20b (`AnalyticsService.mann_whitney_u`). Dois models novos, sem alteração de schema em models existentes; duas extensões aditivas de payload (`resultados`, `exportar-resultados`); um endpoint novo (`reprodutibilidade`).

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: Django REST Framework 3.16, `docker` SDK 7.1.0 (já em uso via `execucao_benchmark`), `ollama` client 0.6.2 (já em uso via `OllamaService`), `psutil` 7.0.0 (já em uso via `ollama_metrics`, US-15) — nenhuma dependência nova.

**Storage**: SQLite (dev) / PostgreSQL (produção local), via Django ORM — dois models novos (`OrchestratorOverheadSample`, `RunEnvironmentSnapshot`), ver data-model.md.

**Testing**: pytest + pytest-django (padrão já usado em `Backend/tests/`), incluindo os testes de integração já estabelecidos em `Backend/tests/integration/benchmarks/`.

**Target Platform**: Linux/Windows com Docker Desktop (RNF-03) — mesma plataforma já suportada pela execução de benchmark existente; captura de versão de Docker/Ollama usa APIs já multiplataforma dos dois clients.

**Project Type**: Web application (backend Django + frontend Next.js já existentes) — esta feature é backend-only; nenhuma tela nova é criada (a superfície de consumo é a API, consumida pela tela de resultados já existente quando o frontend decidir exibir os campos novos).

**Performance Goals**: overhead do orquestrador medido em cada célula deve ficar abaixo de 5% do orçamento de CPU/RAM do perfil daquela célula em condições normais de host (SC-002); a própria medição de overhead (thread de amostragem adicional, mesmo padrão de `ResourceSampler`) não deve adicionar contenção perceptível à célula que está medindo.

**Constraints**: sem novas dependências externas (constituição, princípio VI — YAGNI); sem chamadas a serviços externos (constituição, princípio I — localidade total dos dados); veredito de equivalência estatística reaproveita exatamente o teste e o critério de significância já adotados em US-20b, não introduz um novo método estatístico (decisão de clarificação da spec).

**Scale/Scope**: 2 models novos, ~3 pontos de instrumentação estendidos em `BenchmarkExecutor`, 1 serviço novo (`ReproducibilityService`), 1 endpoint novo, 2 extensões de payload existentes.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Avaliação |
|---|---|
| I. Localidade Total dos Dados | ✅ PASS — nenhuma chamada externa nova; versões de Docker/Ollama e overhead são lidos localmente (client Docker/HTTP Ollama já locais). |
| II. Testes Automatizados Obrigatórios no Core | ✅ PASS (gate de processo) — `OrchestratorOverheadSample`, `RunEnvironmentSnapshot` e `ReproducibilityService` são código de core (coleta de métricas + orquestração) e MUST ter testes automatizados antes do merge, seguindo o mesmo padrão de `tests/benchmarks`/`tests/integration/benchmarks` já existente. |
| III. Logging Estruturado | ✅ PASS (gate de processo) — falhas de captura de versão (FR-008) e overhead acima do limiar (FR-004) MUST ser logadas com `run_id`/`execution_id`, mesmo padrão já usado em `BenchmarkExecutor` (`logger.info`/`logger.warning` com `extra={...}`). |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS — reforça diretamente este princípio: RNF-02 é a extensão natural da reprodutibilidade já exigida pela constituição, adicionando o registro de versões que faltava para sustentar a promessa. |
| V. Separação Estrita Backend / Frontend | ✅ PASS — toda a feature é backend-only; novos dados chegam ao frontend só via os payloads REST já existentes (estendidos), sem acesso direto a dados do backend. |
| VI. Simplicidade e Entrega Incremental | ✅ PASS — nenhuma abstração nova além do necessário; reaproveita padrões existentes em vez de generalizar preventivamente (ver research.md, alternativas rejeitadas em cada decisão). |

Nenhuma violação — Complexity Tracking não se aplica.

## Project Structure

### Documentation (this feature)

```text
specs/rnf01-02-desempenho-reprodutibilidade/
├── plan.md              # Este arquivo
├── research.md          # Fase 0 — decisões técnicas e alternativas rejeitadas
├── data-model.md         # Fase 1 — OrchestratorOverheadSample, RunEnvironmentSnapshot
├── quickstart.md         # Fase 1 — roteiro de validação manual + testes equivalentes
├── contracts/
│   ├── overhead-e-versoes.md   # Extensões aditivas de `resultados`/`exportar-resultados`
│   └── reprodutibilidade.md    # Novo endpoint `reprodutibilidade`
└── tasks.md              # Fase 2 (gerado por /speckit-tasks — não criado aqui)
```

### Source Code (repository root)

```text
Backend/
├── ollama_metrics/
│   ├── models.py                 # + OrchestratorOverheadSample (novo model)
│   ├── services.py                # + sampler do processo orquestrador (espelha ResourceSampler)
│   └── migrations/                # + migration do novo model
├── benchmarks/
│   ├── models/
│   │   └── run_environment_snapshot.py   # NOVO model
│   ├── services/
│   │   ├── benchmark_executor.py  # + captura de versões no início de execute_all();
│   │   │                          #   + amostragem de overhead em _process_task()
│   │   ├── reproducibility_service.py    # NOVO — ReproducibilityService.check()
│   │   └── results_export_service.py     # + bloco "environment" e "orchestrator_overhead"
│   ├── views/
│   │   └── benchmark_viewset.py   # + @action "reprodutibilidade"
│   └── migrations/                 # + migration do novo model
└── tests/
    ├── benchmarks/
    │   ├── test_run_environment_snapshot.py   # NOVO
    │   └── test_reproducibility_service.py    # NOVO
    ├── ollama_metrics/
    │   └── test_orchestrator_overhead.py      # NOVO
    └── integration/benchmarks/
        └── test_reproducibility_endpoint.py   # NOVO

Frontend/   # fora de escopo desta feature (backend-only, RNF-01/RNF-02 não pedem tela nova)
```

**Structure Decision**: segue exatamente a estrutura de apps Django já existente (`benchmarks`, `ollama_metrics`) — nenhum app novo é criado. Os dois models novos entram nos apps que já possuem o domínio equivalente (`ollama_metrics` para amostragem de recursos, `benchmarks` para metadados de configuração/execução), mantendo a mesma fronteira de responsabilidade já usada por `ResourceUsageSample` e `BenchmarkConfiguration` respectivamente.

## Complexity Tracking

*Não se aplica — nenhuma violação de constituição identificada.*
