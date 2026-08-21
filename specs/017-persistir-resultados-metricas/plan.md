# Implementation Plan: Persistir Resultados de Métricas

**Branch**: N/A (implementado antes da adoção do Spec Kit neste projeto) | **Date**: 2026-08-11 (documentação retroativa) | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/017-persistir-resultados-metricas/spec.md`

**Note**: Plano retroativo — implementação já existente (Arthur Taveira, sem SDD). Sem Phase 0/1 formais, mesmo motivo já documentado nas US anteriores desta família.

## Summary

`Execution` (`benchmarks.models`) é o registro central de resultado por repetição — criado em lote por `BenchmarkExecutor.prepare_executions` (`Execution.objects.bulk_create`, um por combinação modelo×perfil×prompt×tentativa), com FKs pra `BenchmarkConfig`, `SlmModel`, `HardwareProfile` (`SET_NULL`), `TextPrompt`. As métricas complementares de US-14/15/15b/16 (`OllamaMetric`/`ResourceUsageSample`) se associam ao mesmo `Execution` via `execution_id` (referência textual, não FK — decisão deliberada de desacoplamento entre apps). `ExecutionSerializer` (DRF) já expõe o resultado como payload JSON-serializável.

## Technical Context

**Language/Version**: Python 3.11+, Django ORM

**Primary Dependencies**: Django REST Framework (serialização) — nenhuma dependência nova específica desta US.

**Storage**: SQLite (dev) — `Execution` (app `benchmarks`, migrations `0001_initial` em diante); `OllamaMetric`/`ResourceUsageSample` (app `ollama_metrics`) associados por `execution_id` textual, não FK.

**Testing**: pytest-django (`Backend/tests/benchmarks/test_executor.py`, `test_execution_serializer.py`) — cobertura de `prepare_executions` (bulk create, matriz completa), preservação de resultados após exclusão de perfil (`on_delete=SET_NULL`, coberto implicitamente pelos testes de US-02/US-03 do app `hardware_profiles`).

**Target Platform**: Backend Django local.

**Project Type**: Modelo de dados central do app `benchmarks`, consumido por praticamente todo o resto do sistema (US-10 a US-13b, e US-18/19/20 futuras).

**Performance Goals**: `bulk_create` usado deliberadamente na criação da matriz de execuções (em vez de N `save()` individuais) — otimização de escrita em lote pra matrizes potencialmente grandes (modelos × perfis × prompts × N).

**Constraints**: Sem constraint bloqueante — o desacoplamento via `execution_id` textual (em vez de FK) entre `benchmarks` e `ollama_metrics` é uma escolha arquitetural deliberada, documentada no próprio código-fonte.

**Scale/Scope**: Model central (`benchmarks.models.Execution`) + `prepare_executions` (`benchmark_executor.py`) + `ExecutionSerializer` — toda a cadeia de US-10 a US-13b já documentada em specs anteriores depende deste esquema.

## Constitution Check

*Reavaliação retroativa — código já implementado.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Persistência 100% local (SQLite/PostgreSQL conforme ambiente) |
| II. Testes Automatizados Obrigatórios | ✅ PASS | `prepare_executions` coberto por múltiplos testes (matriz simples e com perfis), incluindo o caso de bulk create |
| III. Logging Estruturado | N/A | Não aplicável diretamente — esta US é sobre persistência de dados, não sobre eventos de execução |
| IV. Simulação Reproduzível via Docker + cgroups | N/A | Não aplicável diretamente |
| V. Separação Backend/Frontend | ✅ PASS | `ExecutionSerializer` é o contrato estável consumido pelo frontend, via `BenchmarkViewSet`/`ExecutionViewSet` |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Um model central bem normalizado, sem duplicação de dado entre apps (a referência textual entre apps é simplicidade deliberada, não gambiarra — evita acoplamento circular entre `benchmarks` e `ollama_metrics`) |

**Resultado**: Sem violações bloqueantes.

## Project Structure

### Documentation (this feature)

```text
specs/017-persistir-resultados-metricas/
├── plan.md    ← este arquivo
└── spec.md
```

### Source Code (repository root)

```text
Backend/
├── benchmarks/
│   ├── models/
│   │   └── execution.py                 # Execution (model central), ExecutionStatus
│   ├── serializers/
│   │   └── execution_serializer.py      # ExecutionSerializer (contrato JSON)
│   └── services/
│       └── benchmark_executor.py         # prepare_executions (bulk_create da matriz completa)
├── ollama_metrics/
│   └── models.py                         # OllamaMetric/ResourceUsageSample.execution_id
│                                          #   (referência textual, não FK — ver spec.md Assumptions)
```

**Structure Decision**: `Execution` fica no app `benchmarks` (dono da matriz de execução); métricas complementares ficam em `ollama_metrics`, associadas por convenção textual — nenhum app novo criado por esta US especificamente.

## Complexity Tracking

> Sem violações de complexidade formal a justificar. O desacoplamento via `execution_id` textual é documentado como escolha arquitetural deliberada, não como dívida técnica.
