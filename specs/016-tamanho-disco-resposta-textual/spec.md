# Feature Specification: Coletar Tamanho em Disco e Resposta Textual

**Feature Branch**: `016-tamanho-disco-resposta-textual`

**Created**: 2026-08-11 (documentação retroativa — implementado antes desta data)

**Status**: Implemented e confirmado funcionando de ponta a ponta em execução real (validado nesta sessão, 2026-08-11 — `model_disk_size_bytes=1321098329`, `generated_response_text` populado) — documentação SDD escrita depois da implementação (feita por Arthur Taveira, sem seguir o processo Spec Kit), a pedido do usuário.

**Input**: User description: "US-16 — Coletar tamanho em disco e resposta textual. Como sistema, quero coletar o tamanho do modelo em disco e a resposta textual gerada, para permitir avaliação de espaço e qualidade. Critérios de aceitação (Backlog Edge AI PDF, EP-04/US-16): (1) O tamanho em disco de cada modelo é registrado; (2) A resposta textual completa de cada execução é persistida; (3) O número de tokens gerados é registrado."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consultar e registrar o tamanho em disco do modelo (Priority: P1)

Antes de persistir uma repetição, o sistema consulta o tamanho em disco do modelo (via `ollama list`) e registra esse valor junto da métrica da repetição.

**Why this priority**: É um dos dois critérios de aceite centrais da US — sem ele, não há como avaliar o trade-off "espaço em disco vs qualidade/velocidade" entre modelos.

**Independent Test**: Consultar o tamanho de um modelo conhecido na lista simulada de modelos instalados; verificar que o valor retornado bate com o campo `size` do modelo.

**Acceptance Scenarios**:

1. **Given** um modelo presente na lista de modelos instalados do Ollama, **When** `obter_tamanho_em_disco_do_modelo` é chamado, **Then** o tamanho em bytes (`size`) desse modelo é retornado.
2. **Given** que o modelo não está na lista de instalados, **When** a consulta é feita, **Then** o retorno é `None`, sem lançar exceção.
3. **Given** que o Ollama está indisponível (erro de conexão), **When** a consulta é feita, **Then** o retorno é `None`, com um aviso logado, sem lançar exceção.

---

### User Story 2 - Cachear o tamanho em disco por modelo dentro do benchmark (Priority: P2)

Como o tamanho em disco de um modelo não muda durante a execução de um benchmark, o sistema evita consultar o Ollama de novo a cada repetição da mesma célula.

**Why this priority**: É uma otimização (evita N chamadas de rede redundantes por N repetições), não um critério de aceite explícito da US — mas reduz overhead desnecessário sobre o Ollama real (alinhado à Constitution RNF-01).

**Independent Test**: Chamar `obter_tamanho_em_disco_do_modelo` duas vezes seguidas para o mesmo modelo; verificar que a segunda chamada não invoca `list_models()` de novo.

**Acceptance Scenarios**:

1. **Given** que o tamanho de um modelo já foi consultado uma vez, **When** o mesmo modelo é consultado de novo, **Then** o valor é retornado do cache em memória, sem nova chamada ao Ollama.

---

### User Story 3 - Persistir a resposta textual completa e a contagem de tokens (Priority: P1)

Cada repetição persiste o texto completo gerado pelo modelo (não truncado nem resumido) e o número de tokens gerados, junto do restante da métrica da repetição (US-14).

**Why this priority**: É o outro critério central da US — sem o texto completo persistido, não há como avaliar qualidade das respostas depois (US-22, futuro), nem auditar o que o modelo de fato respondeu.

**Independent Test**: Registrar uma repetição com um texto de resposta conhecido; verificar que o texto completo é persistido sem alteração.

**Acceptance Scenarios**:

1. **Given** uma resposta gerada pelo modelo, **When** a repetição é registrada, **Then** `generated_response_text` contém o texto completo, exatamente como recebido.
2. **Given** uma resposta vazia (`""`), **When** a repetição é registrada, **Then** o campo é persistido como string vazia, sem lançar exceção.
3. **Given** uma resposta com `eval_count` presente, **When** a repetição é registrada, **Then** o número de tokens gerados é persistido (já coberto pela extração de campos brutos da US-14, `eval_count`).

---

### Edge Cases

- O modelo aparece na lista de instalados com a chave `"model"` em vez de `"name"` (formato de resposta varia entre versões da API Ollama): tratado — `modelo.get("name") or modelo.get("model")`.
- O campo `size` do modelo vem ausente na resposta do Ollama: `obter_tamanho_em_disco_do_modelo` retorna `None` (não cacheia um valor inválido).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST consultar o tamanho em disco (bytes) do modelo usado em cada repetição, via a lista de modelos instalados do Ollama.
- **FR-002**: O sistema MUST cachear em memória o tamanho já consultado por nome de modelo, evitando consultas redundantes dentro do mesmo processo.
- **FR-003**: O sistema MUST persistir o texto completo da resposta gerada em cada repetição, sem truncamento.
- **FR-004**: O sistema MUST persistir o número de tokens gerados em cada repetição (reaproveitando `eval_count`, já extraído pela US-14).
- **FR-005**: O sistema MUST retornar `None` (não lançar exceção) quando o tamanho em disco não puder ser determinado (modelo não encontrado, Ollama indisponível).

### Key Entities

- **OllamaMetric** (mesma entidade da US-14, campos adicionais desta US): `model_disk_size_bytes`, `generated_response_text`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das repetições bem-sucedidas persistem o texto completo da resposta (confirmado em execução real: resposta de 30 caracteres persistida sem truncamento).
- **SC-002**: O tamanho em disco é consultado no máximo 1 vez por modelo distinto dentro de um benchmark (cache em memória) — confirmado por teste dedicado.
- **SC-003**: 0% de exceções não tratadas quando o tamanho em disco não pode ser determinado.

## Assumptions

- **Cache em memória, não persistido entre execuções do processo**: `_MODEL_DISK_SIZE_CACHE` é um dicionário em memória de processo — reinicia a cada restart do servidor Django, não é compartilhado entre múltiplos workers/processos.
- **Consulta síncrona, bloqueante**: `obter_tamanho_em_disco_do_modelo` é chamada de forma síncrona dentro de `_process_task`, uma vez por repetição bem-sucedida (mitigado pelo cache — só a primeira repetição de cada modelo paga o custo de rede real).
- **Diferente das US-15/15b, esta US não depende do `ResourceSampler`**: usa uma chamada direta e simples ao client Ollama (`list_models()`), o mesmo canal já usado com sucesso para as chamadas de inferência — por isso não herda o gap de integração dessas duas US irmãs.
