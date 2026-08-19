# Feature Specification: Coletar Métricas de Latência e Throughput

**Feature Branch**: `014-metricas-latencia-throughput`

**Created**: 2026-08-11 (documentação retroativa — implementado antes desta data)

**Status**: Implemented — documentação SDD escrita depois da implementação (feita por Arthur Taveira, sem seguir o processo Spec Kit), a pedido do usuário.

**Input**: User description: "US-14 — Coletar métricas de latência e throughput. Como sistema, quero coletar latência e throughput da resposta da API Ollama, para medir a velocidade dos modelos. Critérios de aceitação (Backlog Edge AI PDF, EP-04/US-14): (1) São extraídos total_duration, load_duration, prompt_eval_count, eval_count, eval_duration; (2) Tokens/s e TTFT são calculados a partir desses campos; (3) Respostas com campos ausentes/null são tratadas sem quebrar a coleta; (4) Cada repetição é registrada individualmente (não só o agregado)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Extrair os campos brutos de duração/contagem de cada resposta (Priority: P1)

Toda resposta da API Ollama (`/api/generate`, `/api/chat`) inclui campos de telemetria (`total_duration`, `load_duration`, `prompt_eval_count`, `eval_count`, `eval_duration`, todos em nanossegundos ou contagem). O sistema precisa extrair esses campos de forma consistente pra cada repetição de cada célula do benchmark.

**Why this priority**: É a base de dados crua sobre a qual toda métrica derivada (tokens/s, TTFT) é calculada — sem isso, nenhuma das outras user stories tem o que processar.

**Independent Test**: Passar uma resposta simulada da API Ollama com todos os campos preenchidos; verificar que os 5 campos são extraídos corretamente.

**Acceptance Scenarios**:

1. **Given** uma resposta da API Ollama com `total_duration`, `load_duration`, `prompt_eval_count`, `eval_count`, `eval_duration` preenchidos, **When** os campos são extraídos, **Then** os 5 valores batem exatamente com os da resposta original.

---

### User Story 2 - Calcular tokens/s e TTFT a partir dos campos brutos (Priority: P1)

A partir dos campos extraídos, o sistema calcula throughput (tokens gerados por segundo) e uma aproximação de "tempo até o primeiro token" (TTFT), métricas mais diretamente comparáveis entre modelos do que os campos brutos isolados.

**Why this priority**: É o valor de negócio central da US — sem essas métricas calculadas, o usuário teria que fazer essa conta manualmente por repetição.

**Independent Test**: Passar campos brutos conhecidos (ex.: `eval_count=100`, `eval_duration=2_000_000_000` ns) e verificar que `tokens_per_second` bate com o cálculo esperado (50 tok/s).

**Acceptance Scenarios**:

1. **Given** `eval_count` e `eval_duration` (> 0) presentes, **When** as métricas são calculadas, **Then** `tokens_per_second = eval_count / (eval_duration em segundos)`.
2. **Given** `total_duration` e `eval_duration` presentes, **When** as métricas são calculadas, **Then** `ttft_ms = (total_duration - eval_duration) / 1_000_000` (aproximação: tempo total menos o tempo gasto gerando tokens = tempo até o primeiro token, dado que a API Ollama usada nesta US não expõe um campo de TTFT direto).
3. **Given** um TTFT calculado que dá negativo (dados inconsistentes da API), **When** o valor é validado, **Then** o TTFT é descartado (`None`) em vez de persistido como um valor sem sentido físico, com um aviso logado.

---

### User Story 3 - Não quebrar a coleta quando campos vierem ausentes ou nulos (Priority: P1)

Respostas reais da API Ollama podem, em cenários de erro parcial ou versões diferentes do daemon, vir sem todos os campos esperados (ou a resposta inteira pode ser `None`, num cenário de falha upstream). A coleta de métricas precisa continuar funcionando sem lançar exceção.

**Why this priority**: Sem essa tolerância, uma resposta malformada quebraria a coleta de métricas de uma célula inteira, mascarando o motivo real por um erro de parsing em vez do problema de fato relevante.

**Independent Test**: Passar uma resposta com campos faltando, e depois `None` inteiro; verificar que a extração/registro completa sem lançar exceção, com `has_missing_fields=True`.

**Acceptance Scenarios**:

1. **Given** uma resposta com um ou mais dos 5 campos ausentes/`None`, **When** os campos são extraídos, **Then** cada campo ausente vira `None` (sem exceção), e `has_missing_fields=True` no registro persistido.
2. **Given** a resposta inteira da API é `None` (falha upstream antes de retornar qualquer payload), **When** `registrar_repeticao` é chamado, **Then** o registro é criado com todos os campos brutos `None`, um aviso é logado, e nenhuma exceção sobe.

---

### User Story 4 - Registrar cada repetição individualmente (Priority: P2)

Cada uma das N repetições de uma célula (modelo × prompt) precisa virar um registro próprio de métricas — não um agregado calculado on-the-fly — para permitir análise estatística posterior sobre a distribuição real (US-20, futuro).

**Why this priority**: É um pré-requisito de dados para toda análise estatística futura do framework, mas o valor imediato (ver as métricas de uma chamada) já é entregue pelas US1-3; esta é sobre a granularidade da persistência.

**Independent Test**: Chamar `registrar_repeticao` duas vezes para o mesmo modelo com respostas diferentes; verificar que dois registros `OllamaMetric` distintos são criados (não um só, sobrescrito ou agregado).

**Acceptance Scenarios**:

1. **Given** N chamadas de `registrar_repeticao` para a mesma célula, **When** consultado o banco, **Then** existem N registros `OllamaMetric`, cada um com seu `repetition_number` próprio.

---

### Edge Cases

- `eval_duration` é zero (divisão por zero ao calcular tokens/s): tratado — `tokens_per_second` vira `None` em vez de lançar `ZeroDivisionError`.
- Campos vêm com tipo inesperado (não numérico): tratado via `try/except TypeError`, métrica derivada vira `None`.
- Resposta multimodal (via `client.chat`, não `client.generate`): os mesmos 5 campos brutos existem na resposta do endpoint de chat e são extraídos da mesma forma (a função não distingue a origem da resposta).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST extrair `total_duration`, `load_duration`, `prompt_eval_count`, `eval_count`, `eval_duration` de toda resposta da API Ollama associada a uma repetição de célula.
- **FR-002**: O sistema MUST calcular `tokens_per_second = eval_count / (eval_duration em segundos)` quando ambos os campos estiverem presentes e `eval_duration > 0`.
- **FR-003**: O sistema MUST calcular um TTFT aproximado (`total_duration - eval_duration`, em ms) quando ambos os campos estiverem presentes, descartando o resultado (`None`) se for negativo.
- **FR-004**: O sistema MUST tratar respostas com campos ausentes/nulos (incluindo a resposta inteira sendo `None`) sem lançar exceção, sinalizando isso via `has_missing_fields`.
- **FR-005**: O sistema MUST persistir um registro (`OllamaMetric`) por repetição individual, nunca só um agregado.
- **FR-006**: O sistema MUST preservar a resposta crua da API (`raw_response`) junto do registro, para depuração/auditoria.

### Key Entities

- **OllamaMetric**: uma repetição individual de chamada à API Ollama — campos brutos (`total_duration_ns`, `load_duration_ns`, `prompt_eval_count`, `eval_count`, `eval_duration_ns`), métricas calculadas (`tokens_per_second`, `ttft_ms`), `has_missing_fields`, `raw_response` (JSON), `execution_id` (referência textual à célula, `benchmarks.Execution`), `model_name`, `repetition_number`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das repetições bem-sucedidas de inferência geram exatamente um registro de métricas próprio, sem perda nem agregação prematura.
- **SC-002**: 0% de exceções não tratadas na coleta de métricas quando a resposta da API vem incompleta ou ausente (validado por 5 testes dedicados a esse cenário em `ollama_metrics/tests.py`).
- **SC-003**: Tokens/s e TTFT calculados batem, dentro de arredondamento de ponto flutuante, com o cálculo manual a partir dos campos brutos, para 100% das respostas completas.

## Assumptions

- **TTFT é uma aproximação, não o campo direto da API**: a API do Ollama usada nesta US não expõe um campo nativo de "tempo até o primeiro token" — o valor é derivado (`total_duration - eval_duration`), que representa o tempo gasto em carregamento do modelo + avaliação do prompt antes da geração de tokens começar. Isso é preciso o suficiente pro objetivo da US, mas não é um TTFT medido diretamente token a token.
- **`registrar_repeticoes_em_lote` existe mas não é usada pelo fluxo real**: é uma função utilitária pra registrar várias respostas de uma vez, mas o fluxo real de execução (`benchmark_executor.py`) chama `registrar_repeticao` uma vez por célula processada, não em lote.
- **`execution_log` (FK pra `ExecutionLog`) nunca é preenchido no fluxo real**: `OllamaMetric` tem uma FK opcional pra `execucao_benchmark.ExecutionLog`, mas o vínculo real usado hoje entre uma métrica e a célula do benchmark é `execution_id` (campo de texto, id de `benchmarks.Execution`) — mesma observação já registrada na US-11 sobre `ExecutionLog` não ser populado.
