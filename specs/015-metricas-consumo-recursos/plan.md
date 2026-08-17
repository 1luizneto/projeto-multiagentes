# Implementation Plan: Coletar Métricas de Consumo de Recursos

**Branch**: N/A (implementado antes da adoção do Spec Kit neste projeto) | **Date**: 2026-08-11 (documentação retroativa) | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/015-metricas-consumo-recursos/spec.md`

**Note**: Plano retroativo — implementação já existente (Arthur Taveira, sem SDD). Sem Phase 0/1 formais, mesmo motivo já documentado em `specs/011-restricoes-hardware-docker/plan.md`. **Esta US tem um gap de integração real não resolvido — ver spec.md, "Gap Conhecido".**

## Summary

`ResourceSampler` (`Backend/ollama_metrics/services.py`) roda um loop de amostragem numa thread separada durante a execução de uma função de inferência (`medir_recursos_durante`), tentando 3 estratégias em ordem: `docker stats` do container do Ollama (se `OLLAMA_CONTAINER_NAME` apontar pra ele), processo local via `psutil` (procura por nome contendo "ollama"), ou `unavailable` se nenhuma fonte for encontrada. `registrar_amostragem_recursos` persiste o resultado agregado (pico de RAM, CPU% médio) associado à célula/repetição. **Na integração real com `benchmark_executor.py` (US-10/US-11b), nenhuma das duas primeiras estratégias funciona** — o container criado por perfil tem ID dinâmico (nunca configurado como `OLLAMA_CONTAINER_NAME`) e roda isolado do host (invisível pro `psutil` do host).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: `psutil` (leitura de processos/CPU/RAM do host); `docker` (SDK, opcional — `try/except ImportError`, cai pra `psutil` se ausente).

**Storage**: SQLite (dev) — model `ResourceUsageSample` (app `ollama_metrics`), migration `0002_resourceusagesample.py`.

**Testing**: `unittest.TestCase` (`ollama_metrics/tests.py`, classes `ResourceSamplerTests`, `RegistrarAmostragemRecursosTests`) — testes mockam `psutil`/`docker`, não exercitam o gap de integração real (que só aparece rodando contra o `benchmark_executor.py` de verdade, ver Gap Conhecido no spec.md).

**Target Platform**: Backend Django local; amostragem via thread nativa Python (`threading.Thread`), sem dependência de plataforma além do que `psutil` já abstrai.

**Project Type**: Camada de serviço interna, consumida por `BenchmarkExecutor._process_task` via `medir_recursos_durante`.

**Performance Goals**: Intervalo de amostragem de 200ms — compromisso entre granularidade (captar picos curtos) e overhead do loop de amostragem em si (Constitution RNF-01, overhead do harness deve ser desprezível).

**Constraints**: **Gap de integração real não resolvido** (ver spec.md) — o mecanismo de resolução de fonte (`_resolve_target`) nunca é alimentado com a referência correta do container dinâmico criado pelo `benchmark_executor.py`.

**Scale/Scope**: 1 arquivo de produção compartilhado (`ollama_metrics/services.py`, seção "US-15", linhas ~205-355 + integração em `medir_recursos_durante`) + 1 model (`ResourceUsageSample`, campos desta US) + testes com mocks.

## Constitution Check

*Reavaliação retroativa — código já implementado.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Toda leitura é local (Docker stats do host, ou `psutil` do host) |
| II. Testes Automatizados Obrigatórios | ⚠️ PARCIAL | Testes cobrem o mecanismo isoladamente (com mocks) muito bem, mas não há teste de integração que exercitasse o gap real documentado nesta US — o gap só foi descoberto nesta sessão de documentação retroativa, rodando contra um Ollama real |
| III. Logging Estruturado | ⚠️ PARCIAL | `logger.warning` presente quando nenhuma fonte é encontrada (é literalmente esse warning que revelou o gap), mas sem formato JSON estruturado — mesma observação já feita nas US anteriores desta família |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS (mecanismo) / ❌ FAIL (integração real) | O mecanismo em si é reproduzível; mas como nunca resolve pra `docker_stats` no fluxo real, o objetivo de medir consumo de recursos **dentro** do container restrito não é cumprido hoje |
| V. Separação Backend/Frontend | ✅ PASS | Camada de serviço interna |
| VI. Simplicidade e Entrega Incremental | ✅ PASS (mecanismo) | Estratégia de fallback em cascata é simples de entender; o problema não é complexidade, é a falta do "fio" que conecta o container real ao sampler |

**Resultado**: Sem violações de complexidade a justificar, mas com uma lacuna funcional real (Princípio IV) que deveria ser tratada como dívida técnica prioritária — ver Complexity Tracking abaixo, registrado como constatação, não como decisão consciente de trade-off.

## Project Structure

### Documentation (this feature)

```text
specs/015-metricas-consumo-recursos/
├── plan.md    ← este arquivo
└── spec.md    ← inclui a seção "⚠️ Gap Conhecido"
```

### Source Code (repository root)

```text
Backend/
├── ollama_metrics/
│   ├── models.py         # ResourceUsageSample (campos desta US: peak_ram_mb, avg_cpu_percent,
│   │                      #   sample_count, sampling_interval_ms, sampling_method, raw_samples)
│   ├── services.py        # AmostraRecurso, ResultadoAmostragem (dataclasses), ResourceSampler
│   │                      #   (start/stop/_resolve_target/_loop/_amostrar_docker/_amostrar_psutil),
│   │                      #   medir_recursos_durante, amostrar_recursos (contextmanager alternativo),
│   │                      #   registrar_amostragem_recursos
│   └── migrations/
│       └── 0002_resourceusagesample.py
```

**Structure Decision**: Mesmo app `ollama_metrics` da US-14 — coleta de telemetria de inferência é um domínio coeso. O ponto de integração real (`benchmark_executor.py` chamando `medir_recursos_durante` sem `container_ref`) fica fora deste app, no app `benchmarks`.

## Complexity Tracking

> Sem violações de complexidade formal a justificar. Registro de dívida técnica (não é uma violação de princípio consciente, é uma integração que ficou incompleta):

| Gap | Impacto | Correção sugerida (fora do escopo desta documentação retroativa) |
|-----|---------|------|
| `benchmark_executor.py` não passa `container_ref` pro sampler | `peak_ram_mb`/`avg_cpu_percent` sempre `None` em execução real | Passar `container.id` do container do perfil (já disponível em `_run_profile_cells`) como `container_ref` em `medir_recursos_durante`, e possivelmente trocar a estratégia de `OLLAMA_CONTAINER_NAME` (env var estática) por um parâmetro explícito de container ID dinâmico |
