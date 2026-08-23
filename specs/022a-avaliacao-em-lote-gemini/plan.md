# Implementation Plan: Avaliação de Qualidade em Lote

**Branch**: `022a-avaliacao-em-lote-gemini` (git: `feature-US20a_20b_20c`) | **Date**: 2026-08-21 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/022a-avaliacao-em-lote-gemini/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Substitui, em `QualityJudgeService.evaluate_benchmark()`, a chamada individual `GeminiJudgeClient.judge()` (1 execução = 1 requisição) por um novo método `GeminiJudgeClient.judge_batch()` (até N execuções = 1 requisição, N configurável via `GEMINI_JUDGE_BATCH_SIZE`, padrão 10). Cada item do lote carrega `execution_id`; a resposta esperada é um array JSON com um julgamento por `execution_id`. `judge_batch()` devolve só os julgamentos válidos e reconhecidos (dict `execution_id -> {score, rationale, raw_response}`); qualquer `execution_id` ausente, inválido, ou não pertencente ao lote fica de fora — o chamador trata "ausente do dict" e "falha da requisição inteira" com a mesma granularidade de isolamento já usada hoje (por execução / por lote). Nenhuma dependência nova; reaproveita o retry/backoff de 429 já existente (`_post_with_429_retry`), agora protegendo a requisição do lote como um todo.

## Technical Context

**Language/Version**: Python 3.11+ (Django 6.0.6)

**Primary Dependencies**: Nenhuma nova — `httpx` (já usado por `GeminiJudgeClient`) e `json`/stdlib para montar/parsear o array do lote.

**Storage**: SQLite (dev) / PostgreSQL (prod) — sem migração; `ResponseEvaluation` continua sendo criado um por execução avaliada com sucesso, exatamente como hoje (US-22).

**Testing**: pytest + pytest-django (`Backend/tests/benchmarks/test_gemini_judge_client.py` para `judge_batch()`, `Backend/tests/benchmarks/test_quality_judge_service.py` para a integração do loteamento em `evaluate_benchmark()`)

**Target Platform**: Servidor Linux/Windows local, via Django REST API

**Project Type**: Web service (backend Django) — **esta implementação toca só o backend**

**Performance Goals**: Reduzir o número de requisições externas ao serviço de avaliação de IA em pelo menos 90% para benchmarks com dezenas de execuções elegíveis (SC-001) — não há meta de latência por requisição, o objetivo é ficar dentro do limite de requisições/minuto do tier gratuito.

**Constraints**: NÃO pode regredir o isolamento de falha por execução já existente (US-22 FR-006); NÃO pode alterar a estrutura de resposta pública de `evaluate_benchmark()` (avaliadas/mantidas/sem gabarito/não concluídas/falhas); NÃO pode adicionar dependência nova (stdlib + `httpx` já resolvem, Princípio VI); NÃO pode tocar `frontend/`.

**Scale/Scope**: Um método novo (`judge_batch`) em `GeminiJudgeClient` + reorganização do loop de `QualityJudgeService.evaluate_benchmark()` para chunkar e chamar em lote; um setting novo (`GEMINI_JUDGE_BATCH_SIZE`); nenhuma entidade nova, nenhum endpoint novo.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Localidade Total dos Dados** — N/A quanto a dados de experimento (continuam locais); a chamada ao Gemini já é uma exceção documentada da constituição (v1.1.0, LLM-as-judge, US-22) — este plano só reduz o número de chamadas dessa mesma exceção, não amplia seu escopo.
- **II. Testes Automatizados Obrigatórios no Core** — Aplica-se: `GeminiJudgeClient`/`QualityJudgeService` são core. PASS planejado (TDD: testes de `judge_batch` e da integração do loteamento antes da implementação).
- **III. Logging Estruturado** — Aplica-se: falha de lote inteiro deve logar uma vez por lote (não uma vez por execução do lote), com `execution_ids` afetados no payload — extensão do logging já existente em `evaluate_benchmark()`.
- **IV. Simulação Reproduzível via Docker + cgroups** — N/A.
- **V. Separação Estrita Backend/Frontend** — Reforçado: `evaluate_benchmark()` mantém a mesma forma de resposta pública; loteamento é um detalhe interno do backend, frontend não muda.
- **VI. Simplicidade e Entrega Incremental** — PASS: reaproveita `_post_with_429_retry` sem alteração de assinatura, mantém `responseMimeType: application/json` (sem adicionar `responseSchema`/dependência nova — ver research.md item 1), e resolve um problema real e já vivido pela equipe (não especulativo).

Nenhuma violação a justificar — Complexity Tracking fica vazio.

**Re-check pós-Fase 1**: `data-model.md` e `contracts/judge-batch.md` confirmam que a mudança fica inteiramente dentro de `GeminiJudgeClient`/`QualityJudgeService` (app `benchmarks` já existente), sem entidade nova, sem endpoint novo e sem dependência externa nova. Gates permanecem PASS.

## Project Structure

### Documentation (this feature)

```text
specs/022a-avaliacao-em-lote-gemini/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md         # Phase 1 output (/speckit-plan command)
├── quickstart.md         # Phase 1 output (/speckit-plan command)
├── contracts/            # Phase 1 output (/speckit-plan command)
└── tasks.md              # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

Web application (backend Django + frontend Next.js separados). **Esta implementação toca apenas `Backend/`** — nenhum arquivo em `frontend/` é criado ou modificado.

```text
Backend/
├── config/
│   └── settings.py                          # + GEMINI_JUDGE_BATCH_SIZE (default 10)
├── benchmarks/
│   └── services/
│       ├── gemini_judge_client.py            # + judge_batch(items) -> dict[execution_id, judgment]
│       └── quality_judge_service.py          # evaluate_benchmark(): loop vira chunk + judge_batch
└── tests/
    └── benchmarks/
        ├── test_gemini_judge_client.py        # + testes de judge_batch (sucesso, item ausente/ inválido, id alucinado, lote ilegível, formato inesperado)
        └── test_quality_judge_service.py      # + testes de chunking, isolamento de falha por item e por lote em evaluate_benchmark
```

**Structure Decision**: `judge_batch()` entra em `GeminiJudgeClient` — mesma classe de `judge()`, reaproveitando `_post_with_429_retry` sem alterar sua assinatura (continua recebendo `client, url, api_key, payload` e devolvendo o corpo já decodificado ou levantando exceção). `QualityJudgeService.evaluate_benchmark()` passa a montar lotes de até `settings.GEMINI_JUDGE_BATCH_SIZE` execuções (das que precisam de julgamento, após excluir `kept`) e chamar `judge_batch()` uma vez por lote, mantendo a mesma estrutura de retorno já existente. Sem app/serviço novo, sem endpoint novo. `frontend/` fica fora do diff.

## Complexity Tracking

*Sem violações do Constitution Check — tabela não se aplica.*
