---
description: "Task list (reconstrução retroativa) for US-16 — Coletar Tamanho em Disco e Resposta Textual"
---

# Tasks: Coletar Tamanho em Disco e Resposta Textual

**Input**: Design documents from `specs/016-tamanho-disco-resposta-textual/`

**Nota**: Implementada por Arthur Taveira sem Spec Kit. Tasks reconstruídas retroativamente — todas já concluídas e confirmadas funcionando em execução real (única US desta família sem gap de integração).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Foundational

- [X] T001 `Backend/ollama_metrics/models.py`: `OllamaMetric` — + `model_disk_size_bytes`, `generated_response_text`
- [X] T002 `Backend/ollama_metrics/migrations/0005_ollamametric_disk_size_and_response_text.py` (depende de T001)

---

## Phase 2: User Story 1 — Consultar e registrar tamanho em disco (Priority: P1)

### Implementação — US1

- [X] T003 [US1] `Backend/ollama_metrics/services.py`: `obter_tamanho_em_disco_do_modelo(ollama_service, model_name)` — consulta `list_models()`, trata nome ausente (`"name"` vs `"model"`), tolera erro/modelo não encontrado

### Testes — US1

- [X] T004 [P] [US1] `test_retorna_tamanho_quando_modelo_encontrado`
- [X] T005 [P] [US1] `test_retorna_none_quando_modelo_nao_encontrado`
- [X] T006 [P] [US1] `test_nao_quebra_quando_ollama_esta_indisponivel`
- [X] T007 [P] [US1] `test_usa_campo_model_quando_name_nao_existe_na_resposta`

**Checkpoint**: Tamanho em disco consultado corretamente, tolerando modelo ausente/Ollama indisponível.

---

## Phase 3: User Story 2 — Cachear o tamanho por modelo (Priority: P2)

### Implementação — US2

- [X] T008 [US2] `Backend/ollama_metrics/services.py`: `_MODEL_DISK_SIZE_CACHE` (dict em memória) — checa cache antes de consultar, popula após consulta bem-sucedida (depende de T003)

### Testes — US2

- [X] T009 [P] [US2] `test_cacheia_resultado_e_nao_consulta_o_ollama_de_novo`

**Checkpoint**: Segunda consulta ao mesmo modelo não gera nova chamada de rede.

---

## Phase 4: User Story 3 — Persistir resposta textual completa e tokens (Priority: P1)

### Implementação — US3

- [X] T010 [US3] `Backend/ollama_metrics/services.py`: `registrar_repeticao` — parâmetros `generated_response_text`/`model_disk_size_bytes` (extensão da assinatura já existente desde a US-14)
- [X] T011 [US3] `Backend/benchmarks/services/benchmark_executor.py`: `_process_task` — chama `obter_tamanho_em_disco_do_modelo(svc, task["model_name"])` e repassa `raw_text` (resposta completa) pro `registrar_repeticao` (depende de T003, T010)

### Testes — US3

- [X] T012 [P] [US3] `test_persiste_texto_da_resposta_e_tamanho_em_disco`
- [X] T013 [P] [US3] `test_persiste_resposta_vazia_sem_quebrar`

**Checkpoint**: Resposta textual completa e tamanho em disco persistidos juntos, sem truncamento.

---

## Phase Final: Validação em execução real

- [X] T014 Validação manual contra Ollama real (nesta sessão, 2026-08-11): `model_disk_size_bytes=1321098329`, `generated_response_text` populado com a resposta completa do modelo `llama3.2:1b` — confirma que, diferente de US-15/15b, esta US funciona de ponta a ponta hoje

---

## Notas

- Tasks T001–T013 já estavam concluídas antes desta documentação retroativa ser escrita; T014 é a validação feita durante esta própria sessão de documentação.
