# Implementation Plan: Garantir Execução Sequencial e Isolada

**Branch**: `feature-US11b-Garantir_Execução_Sequencial_e_Isolada` | **Date**: 2026-07-22 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/011b-execucao-sequencial-isolada/spec.md`

## Summary

Formalizar e validar (com testes rigorosos e logs auditáveis) o isolamento sequencial que a US-10 já implementou por decisão de design (`BenchmarkExecutor.execute_all`/`_run_profile_cells` processa perfis e células estritamente em sequência, sem nenhuma primitiva de concorrência — nenhum `ThreadPoolExecutor`/`asyncio` envolvido no caminho real de execução). O trabalho novo desta US é: (1) enriquecer os logs de início/fim de container com `container_id` correlacionável, pra permitir auditoria de que nunca houve sobreposição; (2) adicionar um teste que efetivamente comprova a garantia de "nunca mais de um container ativo", incluindo o caso de reinício por OOM no meio de um perfil; (3) adicionar o aviso documental sobre processos pesados do host (FR-005) ao quickstart já existente da US-10.

## Technical Context

**Language/Version**: Python 3.11+ (mesmo stack da US-10)

**Primary Dependencies**: Nenhuma dependência nova — reaproveita `execucao_benchmark.services.ExecutorDeContainer` e `benchmarks.services.benchmark_executor.BenchmarkExecutor`, ambos já existentes.

**Storage**: N/A — esta US não altera schema nem introduz nova entidade de dados.

**Testing**: pytest + pytest-django — testes novos em `Backend/tests/benchmarks/test_executor.py` (rastreamento de containers ativos concorrentes via mock) e `Backend/execucao_benchmark/tests.py` (log de início de container com `container_id`).

**Target Platform**: Backend Django local; mesma dependência de Docker já existente desde a US-11/US-10.

**Project Type**: Web service REST (backend Django) — nenhum endpoint novo, mudança é interna ao orquestrador de execução.

**Performance Goals**: N/A — esta US não introduz meta de desempenho nova; ao contrário, formaliza uma restrição de execução (sequencial, não paralela) já em vigor.

**Constraints**: Nenhuma primitiva de concorrência (threads, processos, async) pode ser introduzida no caminho de `execute_all`/`_run_profile_cells` — é exatamente o que esta US existe para impedir que regrida no futuro.

**Scale/Scope**: Mudança pontual em 1 arquivo de produção (`execucao_benchmark/services.py`, logging) + testes + 1 seção de documentação.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma mudança de dado ou chamada externa |
| II. Testes Automatizados Obrigatórios | ✅ PASS | Teste novo dedicado a provar ausência de concorrência (núcleo desta US) |
| III. Logging Estruturado | ✅ PASS | É o próprio objeto de FR-004 — log de início/fim de container com `container_id`, usando o logger JSON já configurado desde a US-10 |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS | Reforça a garantia de isolamento que sustenta a fidelidade da simulação |
| V. Separação Backend/Frontend | ✅ PASS | Sem mudança de frontend nem de contrato de API |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Mudança mínima e cirúrgica — sem abstrações novas, sem generalização especulativa |

**Resultado**: Sem violações. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/011b-execucao-sequencial-isolada/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1 (sem alteração de schema — documentado explicitamente)
├── quickstart.md        ← Phase 1
└── tasks.md             ← /speckit-tasks (ainda não criado)
```

Sem `contracts/` nesta US — nenhum endpoint novo nem mudança de contrato de API (mudança é inteiramente interna ao orquestrador de execução, já coberta pelo contrato documentado em `specs/010-iniciar-execucao-benchmark/contracts/`).

### Source Code (repository root)

```text
Backend/
├── execucao_benchmark/
│   └── services.py                 # iniciar_servico_restrito: novo log de início do container (container_id + hardware_profile); log de fim (já existe) ganha container_id pra correlação
├── benchmarks/
│   └── services/
│       └── benchmark_executor.py   # sem mudança de lógica esperada — já sequencial; ajuste cosmético de log se necessário durante os testes
└── tests/
    ├── benchmarks/
    │   └── test_executor.py        # + teste dedicado: rastreia entradas/saídas de containers via mock (contador de "containers ativos") ao longo de um execute_all com múltiplos perfis + reinício por OOM no meio; assert que o contador nunca excede 1
    └── (execucao_benchmark segue com testes em Backend/execucao_benchmark/tests.py — novo caso de log de início com container_id)

specs/010-iniciar-execucao-benchmark/
└── quickstart.md                   # + seção de aviso (FR-005): processos pesados do host devem estar fechados durante a coleta — adicionada nos Pré-requisitos, único quickstart de execução existente no projeto
```

**Structure Decision**: Não é criado nenhum app nem entidade nova. O trabalho fica inteiramente dentro de `execucao_benchmark` (logging) e `benchmarks` (testes), reaproveitando a arquitetura sequencial já decidida na US-10. A documentação do aviso (FR-005) vai para o quickstart da US-10 por ser o único artefato de "como rodar uma execução" que existe no projeto — criar um novo arquivo só para uma frase de aviso violaria o Princípio VI (simplicidade).

## Complexity Tracking

> Sem violações na Constitution Check — seção não aplicável.
