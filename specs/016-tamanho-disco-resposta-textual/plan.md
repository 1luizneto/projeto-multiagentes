# Implementation Plan: Coletar Tamanho em Disco e Resposta Textual

**Branch**: N/A (implementado antes da adoção do Spec Kit neste projeto) | **Date**: 2026-08-11 (documentação retroativa) | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/016-tamanho-disco-resposta-textual/spec.md`

**Note**: Plano retroativo — implementação já existente (Arthur Taveira, sem SDD). Sem Phase 0/1 formais, mesmo motivo já documentado nas US anteriores desta família. **Ao contrário de US-15/15b, esta US não tem gap de integração — confirmada funcionando em execução real durante esta sessão.**

## Summary

`obter_tamanho_em_disco_do_modelo` (`Backend/ollama_metrics/services.py`) consulta `ollama_service.list_models()` (mesmo client já usado pelas chamadas de inferência, sem passar pelo mecanismo de amostragem de recursos das US-15/15b) e cacheia o resultado em memória por nome de modelo. `registrar_repeticao` (US-14) já aceita `model_disk_size_bytes`/`generated_response_text` como parâmetros — `benchmark_executor.py._process_task` os popula a cada repetição bem-sucedida, junto com `eval_count` (número de tokens, já extraído pela US-14).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: Nenhuma nova — reaproveita o client `ollama` já usado por `OllamaService`.

**Storage**: SQLite (dev) — campos adicionais em `OllamaMetric` (migration `0005_ollamametric_disk_size_and_response_text.py`).

**Testing**: `unittest.TestCase` (`ollama_metrics/tests.py`, classe `ObterTamanhoEmDiscoDoModeloTests`); persistência do texto/tamanho coberta em `RegistrarAmostragemComThrottlingTests` (mesma classe de teste da US-15b, reaproveitada por proximidade).

**Target Platform**: Backend Django local — depende só da API HTTP do Ollama já em uso, nenhuma dependência de plataforma nova.

**Project Type**: Camada de serviço interna, consumida por `BenchmarkExecutor._process_task`.

**Performance Goals**: Custo de rede pago no máximo 1x por modelo distinto por processo (cache em memória) — evita N chamadas redundantes por N repetições da mesma célula.

**Constraints**: Nenhuma constraint bloqueante — diferente das US-15/15b, esta US usa o canal HTTP direto do Ollama (já funcional), não o mecanismo de amostragem via Docker/psutil.

**Scale/Scope**: Extensão do mesmo arquivo de produção da US-14/US-15 (`ollama_metrics/services.py`) — `obter_tamanho_em_disco_do_modelo`, `_MODEL_DISK_SIZE_CACHE`, + campos extras já aceitos por `registrar_repeticao` desde a US-14.

## Constitution Check

*Reavaliação retroativa — código já implementado.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Consulta ao Ollama local, mesma instância já usada pra inferência |
| II. Testes Automatizados Obrigatórios | ✅ PASS | 5 testes dedicados (modelo encontrado/não encontrado, Ollama indisponível, formato alternativo de resposta, cache) |
| III. Logging Estruturado | ⚠️ PARCIAL | `logger.warning` presente quando o tamanho não pode ser determinado — mesma observação já feita nas US anteriores desta família |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS | Não aplicável diretamente (é consulta de metadado do modelo, não de simulação de hardware), mas não introduz nenhuma inconsistência com o princípio |
| V. Separação Backend/Frontend | ✅ PASS | Camada de serviço interna |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Uma função + um cache em dicionário — sem abstração além do necessário |

**Resultado**: Sem violações bloqueantes. Única US desta família de métricas (14/15/15b/16) sem gap de integração conhecido.

## Project Structure

### Documentation (this feature)

```text
specs/016-tamanho-disco-resposta-textual/
├── plan.md    ← este arquivo
└── spec.md
```

### Source Code (repository root)

```text
Backend/
├── ollama_metrics/
│   ├── models.py         # OllamaMetric: + model_disk_size_bytes, generated_response_text
│   ├── services.py        # obter_tamanho_em_disco_do_modelo, _MODEL_DISK_SIZE_CACHE
│   │                      #   (registrar_repeticao já aceitava os parâmetros extras desde a US-14)
│   └── migrations/
│       └── 0005_ollamametric_disk_size_and_response_text.py
Backend/benchmarks/
└── services/benchmark_executor.py  # _process_task: chama obter_tamanho_em_disco_do_modelo e
                                      #   repassa generated_response_text pro registrar_repeticao
```

**Structure Decision**: Extensão in-place do mesmo app/arquivo das US-14/15 — sem módulo novo.

## Complexity Tracking

> Sem violações de complexidade a justificar. Sem dívida técnica registrada nesta US (diferente de US-15/15b).
