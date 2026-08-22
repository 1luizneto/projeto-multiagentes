# Implementation Plan: Usabilidade da Interface Web — Resultados, Avaliação e Comparação de Benchmarks (RNF-04)

**Branch**: `feature-RNF-04-Usabilidade-da-interface-web` | **Date**: 2026-08-21 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/rnf04-usabilidade-interface-web/spec.md`

## Summary

O backend já implementa e testa tudo que as três user stories desta RNF precisam: `exportar-resultados/` (US-19) já retorna, por execução, `latency_metrics` (TTFT/tokens-por-segundo reais) e `resource_metrics` (RAM pico/CPU%/clock/temperatura reais) já unidos por `execution_id`; `matriz-comparativa/` (US-20c) já retorna a grade modelo×perfil de um benchmark com marcação de Pareto-ótimo; `avaliar/`+`avaliacoes/` (US-22/22a) já disparam e consultam a avaliação de qualidade; `comparar` (US-21) já compara dois benchmarks lado a lado. Nenhum desses endpoints precisa mudar. O trabalho desta feature é **inteiramente de frontend**: reorganizar `/resultados` (hoje uma página só, misturando granularidades e lendo campos que nunca continham o dado real) em três telas — lista de benchmarks finalizados, detalhe de um benchmark (consumindo `exportar-resultados/` + `matriz-comparativa/` + ação `avaliar/`) e uma tela nova "Comparar" (consumindo `comparar`) — usando os componentes shadcn/ui já padronizados no resto do sistema.

## Technical Context

**Language/Version**: Backend inalterado (Python 3.11+, Django). Frontend: TypeScript 5 + Next.js 16 (React 19) — mesma stack já em uso em `Frontend/`.

**Primary Dependencies**: Nenhuma dependência nova, backend ou frontend. Reaproveita 100% do que já existe: `BenchmarkViewSet` (`exportar-resultados/`, `matriz-comparativa/`, `avaliar/`, `avaliacoes/`, `comparar`, todos já implementados e testados — US-19/020c/022/022a/021), `fetchAPI` (`Frontend/src/lib/api.ts`), e os componentes shadcn/ui já instalados em `Frontend/src/components/ui/`.

**Storage**: Sem alteração — nenhum model novo, nenhuma migration.

**Testing**: Backend: nenhum teste novo obrigatório (nenhum endpoint muda de contrato); se a Fase de tasks identificar necessidade de reforçar algum teste de contrato já existente, é incremental, não um requisito novo desta feature. Frontend: o projeto não tem suíte automatizada estabelecida (ver Assumptions) — validação é manual, ponta-a-ponta por user story, documentada em `quickstart.md`, mesmo padrão já usado nas telas existentes.

**Target Platform**: Web (navegador) — backend Django REST local (`http://localhost:8000` em dev) + frontend Next.js.

**Project Type**: Web application — `Backend/` (Django, inalterado nesta feature) + `Frontend/` (Next.js, todo o trabalho novo).

**Performance Goals**: N/A — nenhum caminho cronometrado de inferência é tocado (RNF-01 não se aplica); todas as chamadas desta feature são leitura pós-execução (`exportar-resultados/`, `matriz-comparativa/`, `comparar`, `avaliacoes/`) ou uma ação explícita do usuário (`avaliar/`), já fora do caminho medido.

**Constraints**: Princípio V (Separação Estrita Backend/Frontend) — o frontend só consome os endpoints REST já documentados; nenhuma lógica de negócio (cálculo de Pareto, `favorable`, elegibilidade de avaliação) migra para o frontend, que só exibe o que o backend já decidiu.

**Scale/Scope**: Três telas no frontend — `/resultados` (lista de benchmarks finalizados, substitui o dropdown "ALL vs 1" atual), `/resultados/[id]` (detalhe — o que hoje é `resultados/page.tsx` filtrado por 1 benchmark, mais matriz/Pareto e o botão "Avaliar Qualidade"), e `/comparar` (nova, US-21). Ajustes pontuais em `Frontend/src/lib/site-nav.ts` (nova entrada, keywords de matriz/Pareto migram pra ela) e `Frontend/src/components/app-sidebar.tsx` (novo item de menu). `Frontend/src/app/benchmarks/[id]/page.tsx` ganha um botão "Ver resultados completos →" para `/resultados/[id]` quando o benchmark termina, mas continua focado em execução/progresso. Nenhum app novo, nenhum model novo, nenhuma migration.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Princípio | Status | Observação |
|-----------|--------|------------|
| I. Localidade Total dos Dados | ✅ PASS | Nenhuma chamada externa nova — a única chamada externa (Gemini, via `avaliar/`) já existe no backend desde a US-22; esta feature só passa a expô-la como um botão, sem mudar nenhuma das 4 condições da exceção já satisfeitas naquela US |
| II. Testes Automatizados Obrigatórios no Core | ✅ PASS (N/A) | Nenhum código de core/backend novo — todos os endpoints consumidos já têm cobertura de teste própria (US-19/020c/021/022/022a); frontend não é "core" pela definição da constituição (Stack & Technology Constraints cita pytest só para o backend) |
| III. Logging Estruturado | ✅ PASS (N/A) | Nenhum log novo necessário — as actions consumidas já logam no backend (`avaliar`, `comparar`, etc.) |
| IV. Simulação Reproduzível via Docker + cgroups | ✅ PASS (N/A) | Esta feature não roda nenhuma simulação — só lê/exibe resultados já persistidos |
| V. Separação Estrita Backend/Frontend | ✅ PASS | Frontend consome exclusivamente endpoints REST já documentados; nenhuma lógica de negócio nova reside no frontend |
| VI. Simplicidade e Entrega Incremental | ✅ PASS | Reaproveita 100% dos endpoints já implementados — nenhum backend novo; as 3 user stories (P1/P2/P3) são entregáveis e demonstráveis de forma independente; componentes shadcn/ui já existentes são reaproveitados (FR-014), sem duplicar UI |

**Resultado**: Nenhuma violação. Prosseguir para Phase 0.

## Project Structure

### Documentation (this feature)

```text
specs/rnf04-usabilidade-interface-web/
├── plan.md              ← este arquivo
├── research.md          ← Phase 0
├── data-model.md        ← Phase 1
├── quickstart.md        ← Phase 1
├── contracts/
│   └── telas-e-endpoints-consumidos.md
└── tasks.md              ← /speckit-tasks (ainda não criado)
```

### Source Code (repository root)

```text
Frontend/
├── src/
│   ├── app/
│   │   ├── resultados/
│   │   │   ├── page.tsx                  # REESCRITO — vira lista de benchmarks finalizados
│   │   │   └── [id]/
│   │   │       └── page.tsx              # NOVO — o que hoje é resultados/page.tsx, filtrado por 1 benchmark
│   │   │                                  #   + matriz comparativa/Pareto (US-20c) + botão "Avaliar Qualidade" (US-22)
│   │   ├── comparar/
│   │   │   └── page.tsx                  # NOVO — US-21, seleciona benchmark_a/benchmark_b, consome `comparar`
│   │   └── benchmarks/
│   │       └── [id]/page.tsx             # + botão "Ver resultados completos →" quando status=COMPLETED
│   ├── components/
│   │   └── app-sidebar.tsx               # + item de menu "Comparar"
│   └── lib/
│       └── site-nav.ts                   # + rota /comparar; keywords de matriz/pareto migram pra ela
└── (Backend/ inalterado nesta feature — ver Summary)
```

**Structure Decision**: Todo o trabalho fica em `Frontend/`. `resultados/page.tsx` atual é dividido em duas rotas (lista + `[id]`), seguindo o padrão de rota dinâmica já usado em `hardware/[id]`, `benchmarks/[id]` e `prompts/[id]`. `comparar/` é um diretório de rota novo, no mesmo nível dos demais. Nenhuma alteração em `Backend/` — todos os endpoints necessários já existem (ver research.md, Decisão 1).

## Complexity Tracking

> Nenhuma violação da Constitution Check — seção não aplicável.
