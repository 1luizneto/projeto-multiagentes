# Implementation Plan: Registrar Clock/Temperatura da CPU

**Branch**: N/A (implementado antes da adoção do Spec Kit neste projeto) | **Date**: 2026-08-11 (documentação retroativa) | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/015b-clock-temperatura-cpu/spec.md`

**Note**: Plano retroativo — implementação já existente (Arthur Taveira, sem SDD). Sem Phase 0/1 formais, mesmo motivo já documentado nas US anteriores desta família. **Herda o mesmo gap de integração real da US-15 — ver spec.md, "Gap Conhecido".**

## Summary

`_ler_clock_e_temperatura()` (`Backend/ollama_metrics/services.py`) lê `psutil.cpu_freq()`/`psutil.sensors_temperatures()`, tolerando ausência de suporte por plataforma. `ResourceSampler` chama essa função a cada amostra (dentro de `_amostrar_docker`/`_amostrar_psutil`) e agrega os valores (`stop()`) junto com o cálculo de throttling (`_detectar_throttling`, limiares fixos de 70% do clock nominal e 85°C). `registrar_amostragem_recursos` (já existente da US-15) persiste os campos extras no mesmo `ResourceUsageSample`. Como esta US depende do mesmo `_resolve_target()` da US-15 nunca resolver pra uma fonte real, os dados de clock/temperatura também nunca são coletados de verdade hoje.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: `psutil` (mesma dependência já usada pela US-15, sem dependência nova).

**Storage**: SQLite (dev) — campos adicionais em `ResourceUsageSample` (migration `0004_resourceusagesample_clock_temp_throttling.py`).

**Testing**: `unittest.TestCase` (`ollama_metrics/tests.py`, classes `LerClockETemperaturaTests`, `DetectarThrottlingTests`, `ResourceSamplerClockETemperaturaTests`, `RegistrarAmostragemComThrottlingTests`).

**Target Platform**: Backend Django local — leitura de clock/temperatura depende do suporte da plataforma via `psutil` (Windows não suporta `sensors_temperatures()`, por exemplo).

**Project Type**: Camada de serviço interna, estendendo `ResourceSampler` já existente (US-15).

**Performance Goals**: N/A explícito — leitura de clock/temperatura é O(1) por amostra, mesmo custo desprezível já aceito pela US-15.

**Constraints**: Mesmo gap de integração real da US-15 (nunca é chamada de verdade no fluxo de benchmark real) — ver Complexity Tracking.

**Scale/Scope**: Extensão do mesmo arquivo de produção da US-15 (`ollama_metrics/services.py`) — `_ler_clock_e_temperatura`, `_detectar_throttling`, campos extras em `AmostraRecurso`/`ResultadoAmostragem`/`ResourceUsageSample`.

## Constitution Check

*Reavaliação retroativa — código já implementado.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Leitura local via `psutil` |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Cobertura ampla do mecanismo isolado (leitura tolerante a plataforma, detecção de throttling com 4 cenários, agregação, persistência) — mesma ressalva da US-15 sobre não haver teste de integração real |
| III. Logging Estruturado | ⚠️ PARCIAL | Mesma observação já registrada nas US anteriores desta família |
| IV. Simulação Reproduzível via Docker + cgroups | ❌ FAIL (integração real) | Mesmo gap herdado da US-15 — nunca coleta dado real no fluxo de benchmark |
| V. Separação Backend/Frontend | ✅ PASS | Camada de serviço interna |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Extensão direta do mecanismo já existente da US-15, sem abstração nova |

**Resultado**: Sem violações de complexidade a justificar; mesma dívida técnica da US-15 registrada em Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/015b-clock-temperatura-cpu/
├── plan.md    ← este arquivo
└── spec.md    ← inclui a seção "⚠️ Gap Conhecido" (herdado da US-15)
```

### Source Code (repository root)

```text
Backend/
├── ollama_metrics/
│   ├── models.py         # ResourceUsageSample: + avg_cpu_freq_mhz, min_cpu_freq_mhz,
│   │                      #   avg_temperature_celsius, max_temperature_celsius,
│   │                      #   throttling_suspected, throttling_reason
│   ├── services.py        # _ler_clock_e_temperatura, ResourceSampler._detectar_throttling,
│   │                      #   AmostraRecurso/ResultadoAmostragem: + campos de clock/temp,
│   │                      #   constantes CPU_THROTTLING_CLOCK_RATIO_THRESHOLD /
│   │                      #   CPU_THROTTLING_TEMPERATURE_THRESHOLD_C
│   └── migrations/
│       └── 0004_resourceusagesample_clock_temp_throttling.py
```

**Structure Decision**: Extensão in-place do mesmo app/arquivo da US-15 — não é um módulo separado, é literalmente a mesma classe `ResourceSampler` ganhando mais campos por amostra.

## Complexity Tracking

> Sem violações de complexidade formal a justificar. Mesma dívida técnica da US-15 (herdada, não nova):

| Gap | Impacto | Correção sugerida |
|-----|---------|------|
| Mesmo gap de `container_ref` não resolvido da US-15 | Clock/temperatura nunca coletados de verdade em execução real | Mesma correção sugerida na US-15 — resolver o `container_ref` primeiro resolve as duas US juntas, já que compartilham o mesmo `ResourceSampler` |
