# Feature Specification: Avaliação de Qualidade em Lote

**Feature Branch**: `022a-avaliacao-em-lote-gemini`

**Created**: 2026-08-21

**Status**: Draft

**Input**: User description: "Evolução da US-22 (Avaliar Qualidade das Respostas): em vez de fazer uma requisição ao Gemini (LLM-as-judge) por execução avaliada, agrupar múltiplas execuções em lote (batch de 10 execuções por requisição, padrão) numa única requisição ao Gemini, para reduzir drasticamente o número de requisições/minuto e evitar o rate limit (429) do tier gratuito da API Gemini. Cada item do lote leva um execution_id que o juiz deve ecoar na resposta (array JSON), preservando o isolamento de falha por execução: se o juiz omitir um execution_id do array de resposta, só aquela execução vira falha; se a requisição do lote inteiro falhar (rede, 429 esgotado após retries), todas as execuções daquele lote específico viram falha, mas os demais lotes seguem intactos. Mantém o retry/backoff de 429 já existente, agora protegendo lotes em vez de itens individuais."

## Clarifications

### Session 2026-08-21

- Q: quando o juiz de IA responde com JSON válido, mas numa estrutura totalmente diferente da esperada (ex.: um objeto único em vez de array, ou itens sem os campos de julgamento), isso deve ser tratado como falha do lote inteiro (mesma regra de resposta ilegível) ou o sistema deve tentar aproveitar o que der pra entender antes de desistir? → A: tratar como falha do lote inteiro, mesma regra já definida para resposta ilegível (FR-005) — sem heurística de extração parcial.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Avaliar um benchmark grande sem esbarrar no limite de requisições (Priority: P1)

Como usuário que dispara a avaliação de qualidade de um benchmark com muitas execuções elegíveis, quero que o sistema agrupe várias execuções por requisição ao serviço de avaliação de IA, para que a avaliação do benchmark inteiro complete com sucesso mesmo quando o número de execuções elegíveis é maior do que o limite de requisições por minuto permitido pela chave de API configurada.

**Why this priority**: É o problema que motivou a feature — hoje, benchmarks com muitas execuções elegíveis estouram o limite de requisições/minuto do tier gratuito da API de avaliação e a avaliação falha em cascata a partir desse ponto. Sem essa capacidade, a US-22 não é utilizável em benchmarks de porte realista.

**Independent Test**: Disparar a avaliação de um benchmark com 30 execuções elegíveis (sem avaliação prévia) e confirmar que todas as 30 recebem score/rationale persistidos usando no máximo 3 requisições ao serviço de avaliação de IA (lotes de 10).

**Acceptance Scenarios**:

1. **Given** um benchmark com 30 execuções elegíveis para avaliação (concluídas, com gabarito, nunca avaliadas), **When** a avaliação é disparada, **Then** o sistema realiza no máximo 3 requisições ao serviço de avaliação de IA e todas as 30 execuções aparecem como avaliadas com sucesso na resposta.
2. **Given** um benchmark com 3 execuções elegíveis (menos que o tamanho de um lote), **When** a avaliação é disparada, **Then** o sistema realiza exatamente 1 requisição contendo as 3 execuções e todas recebem avaliação.
3. **Given** um benchmark com 23 execuções elegíveis, **When** a avaliação é disparada, **Then** o sistema realiza 3 requisições (lotes de 10, 10 e 3).

---

### User Story 2 - Isolar a falha de uma execução dentro de um lote (Priority: P2)

Como usuário, quero que uma falha ao avaliar uma execução específica dentro de um lote não impeça as demais execuções do mesmo lote de serem avaliadas normalmente, para não perder avaliações válidas por causa de um único item problemático.

**Why this priority**: É a garantia que já existe hoje (isolamento de falha por execução, US-22 FR-006) e que não pode regredir com a introdução de lotes — sem isso, agrupar requisições trocaria uma falha isolada por uma falha em cascata dentro do lote, um retrocesso inaceitável.

**Independent Test**: Simular um lote de 10 execuções em que o serviço de avaliação de IA retorna julgamento para apenas 9 delas (1 identificador de execução ausente na resposta) e confirmar que as 9 são persistidas como avaliadas e apenas 1 cai na lista de falhas.

**Acceptance Scenarios**:

1. **Given** um lote de 10 execuções enviado ao serviço de avaliação de IA, **When** a resposta traz julgamento para apenas 9 das 10 execuções, **Then** as 9 execuções com julgamento são persistidas com sucesso e a execução sem julgamento correspondente aparece isolada na lista de falhas.
2. **Given** um lote de 10 execuções, **When** a resposta traz, para uma das execuções, um score fora do intervalo válido ou em formato inválido, **Then** apenas essa execução é registrada como falha e as demais 9 são persistidas normalmente.

---

### User Story 3 - Isolar a falha de um lote inteiro dos demais lotes (Priority: P3)

Como usuário, quero que a falha de um lote inteiro (por exemplo, por indisponibilidade do serviço de avaliação de IA mesmo após novas tentativas) não impeça os demais lotes do mesmo benchmark de serem avaliados, para que um problema pontual afete o mínimo possível do resultado final.

**Why this priority**: Reduz o "raio de explosão" de uma falha de infraestrutura ao tamanho de um lote, em vez do benchmark inteiro — importante, mas de impacto menor que garantir o caminho feliz (US1) e o isolamento fino por execução (US2).

**Independent Test**: Simular 3 lotes de avaliação em que o 2º lote falha de forma definitiva (esgota as novas tentativas) e confirmar que os lotes 1 e 3 são avaliados normalmente enquanto todas as execuções do lote 2 aparecem na lista de falhas.

**Acceptance Scenarios**:

1. **Given** um benchmark cujas execuções elegíveis formam 3 lotes, **When** a requisição do 2º lote falha de forma definitiva, **Then** todas as execuções do 2º lote aparecem na lista de falhas, e as execuções dos lotes 1 e 3 são avaliadas normalmente.

---

### Edge Cases

- O serviço de avaliação de IA retorna, para um lote, um identificador de execução que não pertence a nenhuma execução daquele lote (alucinação): o item é descartado sem afetar o processamento dos demais itens válidos do lote e sem ser persistido.
- O serviço de avaliação de IA retorna uma resposta totalmente ilegível para o lote inteiro (JSON malformado, resposta vazia) **ou** JSON válido mas em estrutura inesperada (não é um array de julgamentos, ou itens sem os campos exigidos): em ambos os casos, todas as execuções do lote caem em falha, igual a uma falha de requisição — sem tentativa de extrair julgamento parcial de uma estrutura não reconhecida.
- Um benchmark tem exatamente um múltiplo exato do tamanho do lote de execuções elegíveis (ex.: 20 execuções, lotes de 10): forma 2 lotes completos, sem lote residual.
- Reavaliação forçada (`force=true`) de um benchmark já avaliado: apenas as execuções que precisam de novo julgamento entram nos lotes; execuções mantidas (`kept`) não são reenviadas.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST agrupar as execuções elegíveis que ainda precisam de julgamento em lotes de até N execuções por requisição ao serviço de avaliação de IA, em vez de uma requisição por execução.
- **FR-002**: Cada item enviado dentro de um lote MUST carregar um identificador de execução, e o sistema MUST exigir que o serviço de avaliação de IA devolva esse mesmo identificador junto com o julgamento correspondente.
- **FR-003**: O sistema MUST persistir o resultado (score e justificativa) de cada execução do lote cujo julgamento tenha sido retornado com sucesso e em formato válido.
- **FR-004**: Quando um item específico do lote não tiver julgamento correspondente na resposta (ausente, formato inválido, ou score fora do intervalo válido), o sistema MUST registrar apenas aquela execução como falha, sem afetar o processamento das demais execuções do mesmo lote.
- **FR-005**: Quando a requisição de um lote inteiro falhar (erro de rede, limite de requisições esgotado após novas tentativas, resposta totalmente ilegível **ou JSON válido em estrutura inesperada, sem tentativa de extração parcial**), o sistema MUST registrar todas as execuções daquele lote como falha e continuar processando os demais lotes normalmente.
- **FR-006**: O sistema MUST manter o comportamento existente de nova tentativa diante de limite de requisições excedido (respeitando o tempo de espera indicado pelo serviço, com espera crescente como alternativa), agora aplicado à requisição do lote como um todo.
- **FR-007**: O sistema MUST continuar retornando, ao final da avaliação de um benchmark, a mesma estrutura de resultado já existente (execuções avaliadas, mantidas, sem gabarito, não concluídas, com falha), independentemente de a avaliação ter sido feita em um ou mais lotes internamente.
- **FR-008**: O tamanho do lote MUST ser configurável no ambiente do sistema (não fixo no código), com valor padrão de 10 execuções por requisição.
- **FR-009**: Julgamentos retornados pelo serviço de avaliação de IA para um identificador de execução que não pertence a nenhuma execução do lote enviado MUST ser descartados, sem interromper o processamento dos demais itens válidos do lote.

### Key Entities

- **Lote de Avaliação**: agrupamento temporário e não persistido de até N execuções elegíveis, montado apenas para reduzir o número de requisições ao serviço de avaliação de IA; não é uma entidade de dados armazenada.
- **Execution**: execução de benchmark já concluída, cujo agrupamento em lotes não altera nenhum dado próprio da execução.
- **ResponseEvaluation**: resultado de avaliação já existente (score, justificativa, modelo julgador); continua sendo criado um por execução avaliada com sucesso, independentemente de o julgamento ter vindo de uma resposta em lote.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para um benchmark com 30 execuções elegíveis avaliadas com sucesso, o número de requisições externas ao serviço de avaliação de IA cai para no máximo 3 (redução de pelo menos 90% frente ao comportamento de uma requisição por execução).
- **SC-002**: Uma falha isolada em uma única execução dentro de um lote de 10 não impede que as outras 9 execuções do mesmo lote sejam avaliadas com sucesso.
- **SC-003**: Uma falha que atinge um lote inteiro não impede que os demais lotes do mesmo benchmark sejam avaliados normalmente.
- **SC-004**: A estrutura do resultado final da avaliação de um benchmark (avaliadas/mantidas/sem gabarito/não concluídas/falhas) permanece no mesmo formato do comportamento atual, sem quebrar quem já consome essa resposta.

## Assumptions

- O tamanho padrão do lote é 10 execuções por requisição — valor definido em conjunto com o usuário como ponto de partida (equilíbrio entre redução de requisições e risco de resposta truncada ou malformada em lotes grandes).
- O tamanho do lote é um valor de configuração do backend (mesmo padrão já usado para `GEMINI_MODEL`), não exposto como parâmetro por chamada da API de avaliação.
- A lista `not_completed` de execuções não concluídas e `missing_ground_truth` de execuções sem gabarito não entram em nenhum lote — o agrupamento se aplica apenas às execuções elegíveis que efetivamente serão julgadas.
- Execuções já avaliadas e mantidas (`kept`, quando `force=false`) não entram em nenhum lote, mesmo estando na lista de elegíveis — mesmo comportamento já existente hoje.
- Não há requisito de processar lotes em paralelo nesta evolução; a ordem de processamento dos lotes pode continuar sequencial.
