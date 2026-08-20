# Implementation Plan: Número Ímpar de Execuções por Benchmark

**Branch**: `007-numero-execucoes-impar` (git: `feature-extra-Validar_Numero_Impar_Execucoes_Benchmark`) | **Date**: 2026-08-19 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/007-numero-execucoes-impar/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Endurece a validação de `number_of_executions` em `BenchmarkConfig`: hoje só exige `>= 1` (e o backlog original, US-07, previa apenas um aviso não-bloqueante abaixo de 20). Passa a **rejeitar** criação/edição via API quando o valor não for ímpar ou for menor que 5, com mensagem explicando o motivo. Aplica-se somente ao ponto de entrada da API pública (`BenchmarkSerializer`); não vira constraint no model, não afeta registros antigos, nem o fluxo de importação de configuração salva (US-09/`ConfigurationImporter`), que já cria o registro fora do serializer e portanto fica naturalmente exento sem nenhuma mudança extra. **Escopo: somente backend** — a parte de frontend (hint + bloqueio client-side) fica documentada na spec como referência futura, fora desta implementação.

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: Django REST Framework 3.16.0 (`BenchmarkSerializer`, `benchmarks.models.BenchmarkConfig`)

**Storage**: SQLite (dev) / PostgreSQL (produção local) — sem migração de schema necessária (campo `number_of_executions` já existe; só muda o `default` do model, o que não requer migration em SQLite/Postgres porque `default` é aplicado em Python, não no schema — confirmar na Fase 0)

**Testing**: pytest + pytest-django (`Backend/tests/benchmarks/`)

**Target Platform**: Servidor Linux/Windows local (Docker), via Django REST API

**Project Type**: Web service (backend Django + frontend Next.js separados) — **esta implementação toca só o backend**

**Performance Goals**: N/A — validação síncrona e trivial (comparação aritmética), sem impacto de performance mensurável

**Constraints**: Não pode alterar `BenchmarkConfig.clean()`/regras de persistência (US2/FR-004 do spec exige que registros antigos continuem editáveis sem forçar correção retroativa); não pode tocar `frontend/` nesta branch (diretriz do usuário)

**Scale/Scope**: Uma única regra de validação em um serializer existente; nenhuma entidade nova, nenhum endpoint novo

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Localidade Total dos Dados** — N/A, não envolve dados externos nem chamadas de rede.
- **II. Testes Automatizados Obrigatórios no Core** — Aplica-se: `BenchmarkConfig`/`BenchmarkSerializer` são código de core (models Django). PASS planejado — testes novos cobrindo a validação serão adicionados antes do merge (ver tasks).
- **III. Logging Estruturado** — N/A: é uma rejeição de validação de entrada (HTTP 400 padrão do DRF), não um "evento de simulação/execução de benchmark" nem "erro de sistema" no sentido do princípio (que mira eventos de execução/Ollama/Docker). Nenhum logging novo necessário.
- **IV. Simulação Reproduzível via Docker + cgroups** — N/A, feature não toca simulação/execução.
- **V. Separação Estrita Backend/Frontend** — Reforçado, não violado: mudança fica inteiramente no backend, comunicada ao frontend só pelo contrato de erro HTTP já existente (400 + corpo de erro do DRF); nenhuma lógica de negócio migra para o frontend.
- **VI. Simplicidade e Entrega Incremental** — PASS: mudança mínima e cirúrgica (um método de validação + um valor de default), sem abstração nova.

Nenhuma violação a justificar — Complexity Tracking fica vazio.

**Re-check pós-Fase 1**: `data-model.md`, `contracts/` e `quickstart.md` confirmam que nenhuma entidade nova, endpoint novo ou dependência externa foi introduzida — os gates acima permanecem PASS sem mudança.

## Project Structure

### Documentation (this feature)

```text
specs/007-numero-execucoes-impar/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md         # Phase 1 output (/speckit-plan command)
├── quickstart.md         # Phase 1 output (/speckit-plan command)
├── contracts/            # Phase 1 output (/speckit-plan command)
└── tasks.md              # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

Repositório é web application (backend Django + frontend Next.js separados, ver [[constitution]] princípio V). **Esta implementação toca apenas os arquivos de `Backend/`** listados abaixo — nenhum arquivo em `frontend/` é criado ou modificado nesta branch.

```text
Backend/
├── benchmarks/
│   ├── models/
│   │   └── benchmark_config.py          # default de number_of_executions: 20 → 21 (ímpar ≥5)
│   └── serializers/
│       └── benchmark_serializer.py      # + validate_number_of_executions()
└── tests/
    └── benchmarks/
        ├── test_api.py                  # + casos de rejeição via API (par / <5) e aceite (ímpar ≥5)
        └── test_analytics_io.py         # + teste de regressão: importação (US-09/FR-008) continua exenta da regra
```

**Structure Decision**: Mudança cirúrgica dentro do app Django `benchmarks` já existente — sem novo módulo, novo serviço ou nova app. Toda a lógica nova vive em `BenchmarkSerializer.validate_number_of_executions` (camada de entrada da API), conforme decidido na spec (regra não vira constraint de model). `frontend/` fica intencionalmente fora do diff.

## Complexity Tracking

*Sem violações do Constitution Check — tabela não se aplica.*
