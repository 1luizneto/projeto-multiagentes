# Implementation Plan: Aplicar Restrições de Hardware via Docker

**Branch**: N/A (implementado antes da adoção do Spec Kit neste projeto) | **Date**: 2026-08-11 (documentação retroativa) | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/011-restricoes-hardware-docker/spec.md`

**Note**: Este plano documenta retroativamente uma implementação já existente (feita por Arthur Taveira, sem SDD, antes das US-10/US-11b). Não há Phase 0 (research)/Phase 1 (data-model/contracts/quickstart) porque não há decisão de design em aberto a resolver — o objetivo aqui é registrar com precisão o que já foi construído.

## Summary

`ExecutorDeContainer` (`Backend/execucao_benchmark/services.py`) usa o SDK Python do Docker (`docker-py`) para criar containers com `nano_cpus`/`mem_limit`/`memswap_limit` derivados de um perfil de hardware simplificado (`HardwareSimples`). Expõe dois modos: `rodar_container` (job one-shot, contextmanager, espera o container terminar sozinho) e `iniciar_servico_restrito` (container de longa duração, usado pelo fluxo real de execução de benchmark desde a US-10, publica porta e monta volume `~/.ollama`). Detecção de OOM via `container.attrs["State"]["OOMKilled"]`. Limpeza garantida via `finally` em ambos os contextmanagers.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: `docker` (SDK Python oficial do Docker, `docker-py`) — única dependência externa desta US.

**Storage**: SQLite (dev) — `ExecutionLog` existe no schema (`execucao_benchmark` app, migration `0001_initial`), mas não é populado pelo fluxo real (ver spec.md, Assumptions).

**Testing**: pytest (`execucao_benchmark/tests.py`, sem `pytest-django` — testes usam mocks do client Docker, não tocam banco de dados).

**Target Platform**: Backend Django local, requer Docker instalado e rodando no host (Windows/Linux, via Docker Desktop ou daemon nativo).

**Project Type**: Camada de serviço interna (sem endpoint REST próprio) — consumida por `benchmarks.services.benchmark_executor.BenchmarkExecutor` (US-10/US-11b/US-12/US-13b) via `ExecutorDeContainer.iniciar_servico_restrito`.

**Performance Goals**: N/A explícito — o overhead de criar/destruir containers é aceito como custo da simulação fiel de hardware (Constitution, Princípio IV), não otimizado nesta US.

**Constraints**: Exige Docker instalado e com o daemon ativo no host; falha explicitamente (não silenciosamente) quando isso não é verdade (`docker_esta_rodando()`).

**Scale/Scope**: 1 arquivo de produção (`execucao_benchmark/services.py`, 204 linhas) + 1 model (`execucao_benchmark/models.py`, hoje não populado no fluxo real) + testes (`execucao_benchmark/tests.py`, 351 linhas, cobertura via mocks do client Docker).

## Constitution Check

*Reavaliação retroativa — código já implementado.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa; Docker roda localmente no host |
| II. Testes Automatizados Obrigatórios | ✅ PASS | `execucao_benchmark/tests.py` cobre criação de container com limites corretos, detecção de OOM, retry de porta publicada, limpeza garantida |
| III. Logging Estruturado | ⚠️ PARCIAL | `logger.info`/`logger.warning` presentes (início/fim de container, erros de limpeza — `container_id` correlacionável, ver US-11b), mas sem `run_id`/timestamp ISO-8601 explícitos no payload do log (usa o formato padrão do `logging` do Python, não JSON estruturado) |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS | É exatamente o propósito desta US — perfis de hardware aplicados via cgroups do Docker, de forma determinística |
| V. Separação Backend/Frontend | ✅ PASS | Camada de serviço interna, sem exposição direta ao frontend |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Duas funções de contextmanager concentram toda a lógica; nenhuma abstração especulativa além do necessário |

**Resultado**: Sem violações bloqueantes. O item III (logging não-JSON) é uma divergência menor em relação à letra da Constitution — não documentada como Complexity Tracking porque não foi uma decisão consciente de trade-off, é uma lacuna a considerar em trabalho futuro nesta área (ex.: ao integrar com RNF-05, Observabilidade e Logging).

## Project Structure

### Documentation (this feature)

```text
specs/011-restricoes-hardware-docker/
├── plan.md    ← este arquivo
└── spec.md
```

Sem `tasks.md` de execução futura — ver `tasks.md` desta pasta para a reconstrução retroativa das tasks já concluídas.

### Source Code (repository root)

```text
Backend/
├── execucao_benchmark/
│   ├── models.py        # ExecutionLog (schema existe, não populado no fluxo real — ver spec.md)
│   ├── services.py       # HardwareSimples, ResultadoExecucao, docker_esta_rodando,
│   │                      #   ExecutorDeContainer (rodar_container, iniciar_servico_restrito,
│   │                      #   obter_porta_publicada, verificou_oom, esperar_e_coletar),
│   │                      #   executar_tarefa (função top-level, caminho legado one-shot)
│   └── migrations/
│       ├── 0001_initial.py
│       └── 0002_alter_executionlog_profile.py
Backend/tests/  (na verdade em Backend/execucao_benchmark/tests.py, fora do padrão pytest-django)
```

**Structure Decision**: App Django dedicado (`execucao_benchmark`), consumido como biblioteca de serviço por `benchmarks.services.benchmark_executor` — não expõe API REST própria. `HardwareProfile` (app `hardware_profiles`) é a fonte de verdade dos perfis; `HardwareSimples` é só uma projeção simplificada usada internamente pela camada Docker.

## Complexity Tracking

> Sem violações que exijam justificativa formal — ver observação sobre logging (Princípio III) no Constitution Check acima, registrada como nota, não como violação de complexidade.
