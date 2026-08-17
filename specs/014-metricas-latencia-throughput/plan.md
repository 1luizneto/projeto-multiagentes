# Implementation Plan: Coletar Métricas de Latência e Throughput

**Branch**: N/A (implementado antes da adoção do Spec Kit neste projeto) | **Date**: 2026-08-11 (documentação retroativa) | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/014-metricas-latencia-throughput/spec.md`

**Note**: Plano retroativo — implementação já existente (Arthur Taveira, sem SDD). Sem Phase 0/1 (research/data-model/contracts/quickstart), pelo mesmo motivo documentado em `specs/011-restricoes-hardware-docker/plan.md`.

## Summary

`Backend/ollama_metrics/services.py` extrai os 5 campos brutos de duração/contagem de qualquer resposta da API Ollama (`extrair_campos_brutos`), calcula `tokens_per_second`/`ttft_ms` (`calcular_metricas`), e persiste um `OllamaMetric` por repetição (`registrar_repeticao`). Chamado por `benchmarks.services.benchmark_executor.BenchmarkExecutor._process_task` logo após cada chamada bem-sucedida ao Ollama, para ambas as células textuais e multimodais.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Nenhuma nova — usa só a resposta já retornada pelo client `ollama` (dict), sem parsing HTTP próprio.

**Storage**: SQLite (dev) — model `OllamaMetric` (app `ollama_metrics`), migrations `0001_initial` a `0003_ollamametric_execution_id`.

**Testing**: `unittest.TestCase`/pytest (`ollama_metrics/tests.py`, classes `ExtrairCamposBrutosTests`, `CalcularMetricasTests`, `RegistrarRepeticaoTests`).

**Target Platform**: Backend Django local — nenhuma dependência de plataforma específica (cálculo puro em Python sobre um dict).

**Project Type**: Camada de serviço interna (sem endpoint REST próprio) — consumida por `BenchmarkExecutor._process_task`.

**Performance Goals**: N/A explícito — extração/cálculo é O(1) por resposta, custo desprezível frente à latência da própria inferência.

**Constraints**: Depende do formato de resposta do client `ollama` (dict com as chaves `total_duration`/`load_duration`/`prompt_eval_count`/`eval_count`/`eval_duration`) — se a API do Ollama mudar esses nomes de campo, a extração silenciosamente retorna `None` para eles (comportamento intencional de tolerância, FR-004), não quebra.

**Scale/Scope**: 1 arquivo de produção compartilhado com US-15/US-15b/US-16 (`ollama_metrics/services.py`, seção inicial do arquivo, linhas ~27-172) + 1 model (`OllamaMetric`, campos específicos desta US) + testes dedicados.

## Constitution Check

*Reavaliação retroativa — código já implementado.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Processa só a resposta já recebida do Ollama local; nenhuma chamada externa nova |
| II. Testes Automatizados Obrigatórios | ✅ PASS | 8 testes dedicados cobrindo extração, cálculo (incluindo casos-limite: divisão por zero, TTFT negativo, campos ausentes) e persistência individual |
| III. Logging Estruturado | ⚠️ PARCIAL | `logger.warning` presente para resposta `None`/campos ausentes/TTFT negativo, mas sem formato JSON estruturado nem `run_id` explícito — mesma observação da US-11 |
| IV. Simulação Reproduzível via Docker + cgroups | N/A | Não aplicável a esta US especificamente (é sobre parsing de métricas, não sobre a simulação de hardware em si) |
| V. Separação Backend/Frontend | ✅ PASS | Camada de serviço interna |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Duas funções puras (`extrair_campos_brutos`, `calcular_metricas`) + uma função de persistência (`registrar_repeticao`) — sem abstração além do necessário |

**Resultado**: Sem violações bloqueantes.

## Project Structure

### Documentation (this feature)

```text
specs/014-metricas-latencia-throughput/
├── plan.md    ← este arquivo
└── spec.md
```

### Source Code (repository root)

```text
Backend/
├── ollama_metrics/
│   ├── models.py         # OllamaMetric (campos desta US: total_duration_ns, load_duration_ns,
│   │                      #   prompt_eval_count, eval_count, eval_duration_ns, tokens_per_second,
│   │                      #   ttft_ms, has_missing_fields, raw_response)
│   ├── services.py        # extrair_campos_brutos, calcular_metricas (MetricasCalculadas),
│   │                      #   registrar_repeticao, registrar_repeticoes_em_lote (não usada no fluxo real)
│   └── migrations/
│       ├── 0001_initial.py
│       ├── 0003_ollamametric_execution_id.py
│       └── 0004_alter_ollamametric_execution_log.py
```

**Structure Decision**: Compartilha o app `ollama_metrics` com US-15/US-15b/US-16 (todas sobre coleta de telemetria de inferência) — sem app dedicado só pra esta US, pela proximidade de domínio.

## Complexity Tracking

> Sem violações que exijam justificativa formal.
