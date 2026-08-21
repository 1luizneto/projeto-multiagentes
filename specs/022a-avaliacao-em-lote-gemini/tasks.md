---

description: "Task list template for feature implementation"
---

# Tasks: Avaliação de Qualidade em Lote

**Input**: Design documents from `/specs/022a-avaliacao-em-lote-gemini/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md (todos presentes)

**Escopo**: Backend only (Django/DRF). Sem tasks de frontend.

**Tests**: Incluídos, mesmo critério das features anteriores (US-07, US-20a, US-20b).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Pode rodar em paralelo (arquivo diferente, sem dependência de tasks incompletas)
- **[Story]**: US1, US2 ou US3 (spec.md)

## Path Conventions

Toda a feature fica em `Backend/`:
- `Backend/config/settings.py`
- `Backend/benchmarks/services/gemini_judge_client.py`
- `Backend/benchmarks/services/quality_judge_service.py`
- `Backend/tests/benchmarks/test_gemini_judge_client.py`
- `Backend/tests/benchmarks/test_quality_judge_service.py`
- `Backend/tests/benchmarks/test_api.py` (mocks de `GeminiJudgeClient.judge` em `TestQualityEvaluationAPI`/`TestQualityEvaluationsQueryAPI` — achado E1 do `/speckit-analyze`)

---

## Phase 1: Setup

- [X] T001 Confirmar branch `022a-avaliacao-em-lote-gemini` / `feature-US20a_20b_20c` ativa e venv de `Backend/` já instalado (reaproveita o venv das features anteriores)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Disponibilizar o tamanho do lote como configuração (FR-008) — pré-requisito de `judge_batch()` (US1) e do chunking em `evaluate_benchmark()` (US1/US2/US3). Config/glue, sem teste dedicado (mesmo tratamento já dado a `GEMINI_MODEL`, isento pela constituição Princípio II).

**⚠️ CRITICAL**: Nenhuma task de US1/US2/US3 deve começar antes desta fase estar completa.

- [X] T002 Adicionar `GEMINI_JUDGE_BATCH_SIZE = int(os.environ.get('GEMINI_JUDGE_BATCH_SIZE', '10'))` em `Backend/config/settings.py`, junto de `GEMINI_MODEL` (research.md item 4)

**Checkpoint**: Tamanho de lote configurável disponível — US1 pode começar.

---

## Phase 3: User Story 1 - Avaliar um benchmark grande sem esbarrar no limite de requisições (Priority: P1) 🎯 MVP

**Goal**: `QualityJudgeService.evaluate_benchmark()` agrupa as execuções que precisam de julgamento em lotes de até `GEMINI_JUDGE_BATCH_SIZE` e chama `GeminiJudgeClient.judge_batch()` uma vez por lote, em vez de `judge()` uma vez por execução — reduzindo drasticamente o número de requisições ao Gemini.

**Independent Test**: Disparar a avaliação de um benchmark com 23 execuções elegíveis (nunca avaliadas) com `GEMINI_JUDGE_BATCH_SIZE=10` e confirmar 3 chamadas a `judge_batch()` (não 23 a `judge()`), com as 23 execuções aparecendo em `evaluated`.

### Tests for User Story 1 ⚠️

> Escrever estes testes PRIMEIRO — devem falhar antes de T006-T008.

- [X] T003 [P] [US1] Teste: `GeminiJudgeClient.judge_batch(items)` monta uma única requisição HTTP contendo todos os itens do lote (cada um com `execution_id`/prompt/gabarito/resposta gerada) e, para uma resposta com array JSON completo (julgamento válido pra todos os itens), devolve `dict[execution_id, {score, rationale, raw_response}]` com todas as chaves esperadas, em `Backend/tests/benchmarks/test_gemini_judge_client.py`
- [X] T004 [US1] Teste: `QualityJudgeService.evaluate_benchmark()` com N execuções elegíveis (nunca avaliadas) e `GEMINI_JUDGE_BATCH_SIZE` sobrescrito para um valor pequeno (ex.: 2, via fixture `settings`) chama `judge_batch()` `ceil(N/batch_size)` vezes (não `judge()` N vezes) e todas as N aparecem em `evaluated` com `ResponseEvaluation` persistida, em `Backend/tests/benchmarks/test_quality_judge_service.py` — incluir um caso com N múltiplo exato de `batch_size` (ex.: N=4, batch_size=2) confirmando exatamente `N/batch_size` lotes, sem lote residual extra (edge case spec.md, achado E2 do `/speckit-analyze`)
- [X] T005 [US1] Teste: `evaluate_benchmark()` com menos execuções elegíveis do que `GEMINI_JUDGE_BATCH_SIZE` faz exatamente 1 chamada a `judge_batch()` contendo todas elas (edge case spec.md — lote residual único), em `Backend/tests/benchmarks/test_quality_judge_service.py`

### Implementation for User Story 1

- [X] T006 [US1] Implementar `GeminiJudgeClient.judge_batch(items: list[dict]) -> dict[str, dict]` em `Backend/benchmarks/services/gemini_judge_client.py`: monta o prompt com o array de itens (instrução pedindo array JSON de saída, um `{execution_id, score, rationale}` por item — research.md item 1), reaproveita `_post_with_429_retry` sem alterar sua assinatura, parseia a resposta como lista e monta o dict de retorno só com itens válidos (`execution_id` pertence ao lote enviado, `score` numérico em `[0.0, 1.0]`, `rationale` string — contrato completo de `contracts/judge-batch.md`, research.md itens 2-3) (depends on T003) — implementação já inclui a validação/descarte completa do contrato (US2/US3 reaproveitam sem código adicional)
- [X] T007 [US1] Refatorar `QualityJudgeService.evaluate_benchmark()` em `Backend/benchmarks/services/quality_judge_service.py`: montar a lista de execuções que precisam de julgamento (elegíveis menos `kept`), fatiar em lotes de até `settings.GEMINI_JUDGE_BATCH_SIZE`, chamar `judge_batch()` uma vez por lote e, para cada `execution_id` do lote presente no dict retornado, persistir `ResponseEvaluation` e adicionar a `evaluated` — mantendo a mesma estrutura de resposta pública já existente (FR-007) (depends on T006, T004-T005 existirem como testes falhando) — já inclui o `try/except` por lote (US3) desde a primeira versão
- [X] T008 [US1] Atualizar os testes já existentes que mockavam `GeminiJudgeClient.judge` diretamente para mockar `judge_batch` (nova assinatura, retorno `dict[execution_id, judgment]`), preservando as mesmas asserções de comportamento observável — sem isso a suíte quebra com o refactor de T007 (depends on T007). Dois arquivos, achado E1 do `/speckit-analyze`:
  - `Backend/tests/benchmarks/test_quality_judge_service.py` — classificação elegível/sem gabarito/não concluída, `kept`/`force`, prompt multimodal, benchmark sem elegíveis
  - `Backend/tests/benchmarks/test_api.py` — `TestQualityEvaluationAPI` (`mock_client.judge.return_value`, `judge.call_count == 1`/`== 2`) e `TestQualityEvaluationsQueryAPI` (`mock_client.judge.return_value`, `judge.reset_mock()`) — também atualizados os 2 spots equivalentes em `TestBenchmarkComparisonAPI`/`TestResultsExportAPI` (mesma asserção "nunca chama o juiz")
- [X] T009 [US1] Rodar `pytest tests/benchmarks/test_gemini_judge_client.py tests/benchmarks/test_quality_judge_service.py` e confirmar que T003-T005 e T008 passam (depends on T006, T007, T008) — 78/78 passando (incluindo `test_api.py`), de primeira após T007

**Checkpoint**: User Story 1 completa e testável de forma independente — MVP alcançado (redução real do número de requisições).

---

## Phase 4: User Story 2 - Isolar a falha de uma execução dentro de um lote (Priority: P2)

**Goal**: Confirmar que `judge_batch()` descarta itens inválidos/não reconhecidos sem afetar os demais itens do mesmo lote, e que `evaluate_benchmark()` trata um `execution_id` do lote ausente do dict retornado como falha isolada daquela execução — sem regredir as demais.

**Independent Test**: Simular um lote de 10 execuções em que a resposta do Gemini traz julgamento válido para só 9 delas (1 `execution_id` ausente) e confirmar que as 9 aparecem em `evaluated` e a 10ª isolada em `failures`.

### Tests for User Story 2 ⚠️

- [X] T010 [P] [US2] Teste: `judge_batch()` com resposta que omite o `execution_id` de 1 item do array retorna um dict sem essa chave, com as demais chaves presentes e válidas, em `Backend/tests/benchmarks/test_gemini_judge_client.py`
- [X] T011 [P] [US2] Teste: `judge_batch()` com um item cujo `score` está fora de `[0.0, 1.0]` (ou não é numérico) descarta esse item específico do dict retornado, mantendo os demais itens válidos do mesmo lote (FR-004), em `Backend/tests/benchmarks/test_gemini_judge_client.py`
- [X] T012 [P] [US2] Teste: `judge_batch()` descarta um `execution_id` retornado que não pertence a nenhum item do lote enviado (alucinação), sem afetar o processamento dos demais itens válidos (FR-009, edge case spec.md), em `Backend/tests/benchmarks/test_gemini_judge_client.py`
- [X] T013 [US2] Teste: `evaluate_benchmark()` com um lote de 10 onde 1 execução fica sem julgamento correspondente — as outras 9 aparecem em `evaluated` com `ResponseEvaluation` persistida, a 10ª aparece isolada em `failures`, em `Backend/tests/benchmarks/test_quality_judge_service.py`

### Implementation for User Story 2

- [X] T014 [US2] Rodar T010-T013 contra a implementação de `judge_batch()`/`evaluate_benchmark()` de T006-T007 (que, seguindo o contrato completo de `contracts/judge-batch.md`, já deveria validar e descartar itens inválidos/não reconhecidos) e confirmar que passam sem código adicional; se algum falhar, ajustar `Backend/benchmarks/services/gemini_judge_client.py` ou `Backend/benchmarks/services/quality_judge_service.py` (depends on T006, T007, T010-T013) — confirmado: passou de primeira, sem nenhum código adicional

**Checkpoint**: User Stories 1 e 2 completas — isolamento por item confirmado.

---

## Phase 5: User Story 3 - Isolar a falha de um lote inteiro dos demais lotes (Priority: P3)

**Goal**: Quando a requisição de um lote falha de forma definitiva (rede, 429 esgotado, resposta ilegível ou JSON válido em formato inesperado), todas as execuções daquele lote específico caem em falha, e os demais lotes do mesmo benchmark seguem sendo avaliados normalmente.

**Independent Test**: Simular 3 lotes de avaliação em que o 2º falha de forma definitiva e confirmar que todas as execuções do 2º lote aparecem em `failures`, enquanto os lotes 1 e 3 são avaliados normalmente.

### Tests for User Story 3 ⚠️

- [X] T015 [P] [US3] Teste: `judge_batch()` levanta exceção quando a requisição HTTP falha (erro de rede, HTTP 4xx/5xx diferente de 429, 429 esgotado após `_post_with_429_retry`) — reaproveitando o mesmo comportamento de retry já coberto para `judge()`, agora aplicado a `judge_batch()`, em `Backend/tests/benchmarks/test_gemini_judge_client.py`
- [X] T016 [P] [US3] Teste: `judge_batch()` levanta exceção quando o corpo retornado é JSON malformado, resposta vazia, ou JSON válido mas em estrutura inesperada (não é uma lista de objetos de julgamento — decisão de `/speckit-clarify`, FR-005), em `Backend/tests/benchmarks/test_gemini_judge_client.py`
- [X] T017 [US3] Teste: `evaluate_benchmark()` com execuções elegíveis formando 3 lotes, onde a chamada a `judge_batch()` do 2º lote levanta exceção — todas as execuções do 2º lote aparecem em `failures` com uma mensagem de erro, e as execuções dos lotes 1 e 3 aparecem normalmente em `evaluated` (FR-005/SC-003), em `Backend/tests/benchmarks/test_quality_judge_service.py`

### Implementation for User Story 3

- [X] T018 [US3] Em `judge_batch()` (`Backend/benchmarks/services/gemini_judge_client.py`): validar que o corpo parseado é uma lista de objetos antes de processar item a item, levantando `ValueError` caso contrário — mesma política de propagação de erro já usada por `judge()` (depends on T006, T015-T016 existirem como testes falhando) — já implementado em T006
- [X] T019 [US3] Em `evaluate_benchmark()` (`Backend/benchmarks/services/quality_judge_service.py`): envolver a chamada a `judge_batch()` de cada lote num `try/except` — em caso de exceção, adicionar todas as execuções daquele lote a `failures` (mensagem única) e logar uma vez por lote com os `execution_ids` afetados no payload (Princípio III), seguindo para o próximo lote sem abortar (depends on T007, T017 existir como teste falhando) — já implementado em T007
- [X] T020 [US3] Rodar T015-T017 e confirmar que passam (depends on T018, T019) — confirmado: passou de primeira, sem nenhum código adicional

**Checkpoint**: Todas as user stories completas.

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T021 [P] Rodar a suíte completa (`cd Backend && venv\Scripts\python.exe -m pytest -q`) e confirmar zero regressão — em particular `test_gemini_judge_client.py`/`test_quality_judge_service.py` (US-22) e qualquer teste que dependesse do comportamento anterior de `judge()` sendo chamado por execução — confirmado: 339 passed, 1 xfailed (era 326 passed, 1 xfailed antes desta feature — +13 testes novos, zero regressão)
- [X] T022 Rodar a validação completa de `quickstart.md`: os 4 cenários via testes automatizados equivalentes (depends on T001-T021); checagem manual via Postman/curl de `POST /avaliar/` fica por sua conta, como de costume — os 4 cenários batem com T004 (caminho feliz), T013 (item isolado), T017 (lote isolado) e os testes de `kept`/`force` de T008 (cenário 4)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Sem dependências.
- **Foundational (Phase 2)**: Depende do Setup — BLOQUEIA US1, US2 e US3 (`GEMINI_JUDGE_BATCH_SIZE` é a base do chunking).
- **User Story 1 (Phase 3)**: Depende do Foundational. É o MVP — implementa `judge_batch()` e o chunking em `evaluate_benchmark()`.
- **User Story 2 (Phase 4)**: Depende de US1 (T006, T007) — a validação/descarte por item já é parte do contrato implementado em T006; US2 é sobretudo verificação com testes dedicados (mesmo padrão de `020b`/US2).
- **User Story 3 (Phase 5)**: Depende de US1 (T006, T007) — não depende de US2.
- **Polish (Phase 6)**: Depende de US1, US2 e US3 completas.

### Within Each User Story

- Testes escritos e falhando antes da implementação (T003-T005 antes de T006-T008; T010-T013 antes de T014; T015-T017 antes de T018-T019).

### Parallel Opportunities

- T003 pode rodar em paralelo com a escrita de T004-T005 (arquivos de teste diferentes: client vs service).
- T010-T012 (todos em `test_gemini_judge_client.py`, mas casos independentes) podem ser escritos em paralelo entre si.
- T015-T016 (mesmo arquivo, casos independentes) podem ser escritos em paralelo entre si.
- T021 (Polish, suíte completa) é o único candidato a `[P]` na fase final.

---

## Parallel Example: User Story 1

```bash
# Testes de US1 podem ser escritos em paralelo (arquivos diferentes):
Task: "Teste judge_batch() com resposta completa em test_gemini_judge_client.py"
Task: "Teste evaluate_benchmark() chama judge_batch() ceil(N/batch_size) vezes em test_quality_judge_service.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 apenas)

1. Phase 1: Setup (T001)
2. Phase 2: Foundational (T002) — CRÍTICO, bloqueia tudo
3. Phase 3: User Story 1 (T003-T009)
4. **PARAR e VALIDAR**: rodar T003-T005 isoladamente, conferir manualmente via Postman que uma avaliação de benchmark grande faz poucas requisições
5. Esse ponto já é um incremento demonstrável (o problema de rate limit deixa de ocorrer)

### Incremental Delivery

1. Setup + Foundational → tamanho de lote configurável disponível
2. User Story 1 → testar isoladamente → MVP (loteamento reduz requisições)
3. User Story 2 → testar isoladamente → isolamento de falha por item confirmado
4. User Story 3 → testar isoladamente → isolamento de falha por lote confirmado
5. Polish (T021-T022) → confirma zero regressão em US-22 e valida o quickstart completo
