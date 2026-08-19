# Feature Specification: Avaliar Qualidade das Respostas

**Feature Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (continuando na branch atual)

**Created**: 2026-08-18

**Status**: Draft

**Input**: User description: "US-22 — Avaliar qualidade das respostas dos modelos. Como usuário, quero avaliar a qualidade das respostas dos modelos, para que a comparação considere utilidade e não só desempenho. Critérios de aceite oficiais do backlog (EP-05/US-22): (1) para prompts com ground-truth, há avaliação objetiva (correção automática); (2) para prompts abertos, há uma rubrica simples (correção, utilidade, clareza); (3) opcionalmente, suporte a LLM-as-judge com documentação do viés; (4) a nota de qualidade integra a matriz comparativa."

## Decisão de Projeto (diverge do backlog de propósito)

O backlog original descreve dois caminhos de avaliação separados (correção automática objetiva para prompts com gabarito vs. rubrica simples para prompts abertos), com suporte a LLM-as-judge marcado como opcional. Nesta sessão, o usuário decidiu **unificar tudo num único mecanismo**: todo prompt relevante para avaliação de qualidade tem uma resposta-gabarito (ground-truth) cadastrada manualmente no campo `expected_response` já existente na biblioteca de prompts (feature 006c). Um único juiz de IA (Gemini, chave fornecida pelo usuário) sempre compara a resposta gerada pelo modelo com esse gabarito e produz uma nota/avaliação — não existem mais "rubrica sem gabarito" nem "correção automática" como mecanismos separados. O proxy de qualidade ingênuo hoje existente no sistema (comparação simples de sobreposição de texto) deixa de ser usado depois desta US. Esta decisão está registrada aqui porque diverge do texto literal do backlog — é a fonte de verdade para esta US, não o texto original.

## Clarifications

### Session 2026-08-18

- Q: Quando o usuário dispara uma nova avaliação num benchmark que já foi avaliado antes, a chamada reprocessa todas as execuções elegíveis de novo (custo extra), ou só as que ainda não têm nenhuma avaliação? → A: Padrão é avaliar só o que falta (execuções sem nenhuma avaliação ainda); reavaliar execuções já avaliadas exige um parâmetro explícito opcional de "forçar reavaliação" — sem esse parâmetro, o padrão nunca reprocessa o que já tem avaliação.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Avaliar as respostas de um benchmark já concluído (Priority: P1)

Como usuário do framework, depois que um benchmark termina e eu já vejo suas respostas/métricas, quero disparar uma avaliação de qualidade que compare cada resposta gerada pelo modelo com o gabarito cadastrado no prompt correspondente, para saber não só o quão rápido/eficiente cada modelo foi, mas também o quão boas foram as respostas.

**Why this priority**: É o valor central da US — sem isso não existe "avaliar qualidade", só desempenho puro.

**Independent Test**: Executar um benchmark com pelo menos um prompt com gabarito cadastrado, esperar a conclusão, disparar a avaliação e verificar que cada execução elegível recebe uma nota/avaliação vinda do juiz.

**Acceptance Scenarios**:

1. **Given** um benchmark com execuções concluídas cujos prompts têm gabarito cadastrado, **When** o usuário dispara a avaliação de qualidade, **Then** cada execução elegível recebe uma nota/avaliação comparando a resposta gerada com o gabarito, persistida para consulta posterior.
2. **Given** um benchmark com execuções cujos prompts NÃO têm gabarito cadastrado, **When** o usuário dispara a avaliação, **Then** essas execuções são claramente marcadas como "sem gabarito disponível" — não geram erro nem interrompem a avaliação das demais.
3. **Given** um benchmark com execuções que falharam/tiveram timeout/foram puladas, **When** o usuário dispara a avaliação, **Then** essas execuções são claramente marcadas como não-avaliáveis (não completaram) — não geram erro.
4. **Given** nenhuma chave de acesso ao juiz de IA configurada no ambiente, **When** o usuário tenta disparar a avaliação, **Then** o sistema recusa a solicitação com uma mensagem clara — nunca prossegue silenciosamente sem avaliar.
5. **Given** uma chamada ao juiz de IA falha para uma execução específica (erro de rede, resposta inválida), **When** o restante das execuções elegíveis ainda pode ser avaliado, **Then** a falha daquela execução é reportada isoladamente e não impede a avaliação das demais.
6. **Given** um benchmark com execuções que já têm avaliação registrada, **When** o usuário dispara a avaliação novamente sem pedir reavaliação forçada, **Then** essas execuções já avaliadas são mantidas como estão (sem nova chamada ao juiz de IA para elas) — só execuções ainda sem nenhuma avaliação são processadas.
7. **Given** um benchmark com execuções que já têm avaliação registrada, **When** o usuário dispara a avaliação pedindo explicitamente reavaliação forçada, **Then** essas execuções são reavaliadas, e o resultado novo se soma ao histórico (FR-008) sem apagar o anterior.

---

### User Story 2 - Consultar avaliações já feitas sem gerar novo custo (Priority: P2)

Como usuário, depois de já ter avaliado um benchmark, quero conseguir ver essas avaliações de novo (nota, justificativa, quais execuções foram/não foram avaliadas e por quê) sem precisar disparar uma nova chamada ao juiz de IA — evitando custo e tempo repetidos.

**Why this priority**: Sem isso, a única forma de ver uma avaliação já feita seria rodar tudo de novo, gerando custo e chamadas externas desnecessárias — contraria diretamente o espírito da RNF-06 (nenhum dado sai sem ação explícita, e ações explícitas não deveriam ser forçadas a se repetir à toa).

**Independent Test**: Avaliar um benchmark, depois consultar os resultados numa chamada separada e confirmar que os mesmos dados aparecem, sem uma nova chamada externa acontecer.

**Acceptance Scenarios**:

1. **Given** um benchmark já avaliado anteriormente, **When** o usuário consulta as avaliações, **Then** os dados persistidos (nota, justificativa, execuções sem gabarito/não-avaliáveis) são retornados sem nenhuma nova chamada ao juiz de IA.
2. **Given** um benchmark que nunca foi avaliado, **When** o usuário consulta as avaliações, **Then** o sistema indica claramente que ainda não há avaliação — não é tratado como erro.

---

### User Story 3 - Ver a nota de qualidade real na comparação e na exportação de benchmarks (Priority: P2)

Como usuário, depois de avaliar um benchmark, quero que a comparação entre dois benchmarks (US-21) e a exportação de resultados em JSON (US-19) — que hoje só mostram um proxy de qualidade ingênuo — passem a mostrar a nota de verdade vinda do juiz de IA, para que eu não precise consultar a avaliação em separado pra saber se um modelo realmente respondeu melhor que outro.

**Why this priority**: Fecha o critério oficial "a nota de qualidade integra a matriz comparativa" e evita que US-19/US-21 continuem reportando um número que o próprio sistema já sabe não ser mais a fonte de verdade.

**Independent Test**: Avaliar um benchmark, depois comparar esse benchmark com outro (US-21) e exportá-lo (US-19); confirmar que os dois refletem a avaliação real, não mais o proxy ingênuo.

**Acceptance Scenarios**:

1. **Given** um benchmark com execuções já avaliadas pelo juiz de IA, **When** o usuário compara esse benchmark com outro (US-21), **Then** o bloco de qualidade da comparação usa a avaliação mais recente de cada execução (FR-008), não mais o proxy ingênuo.
2. **Given** um benchmark com execuções já avaliadas, **When** o usuário exporta os resultados em JSON (US-19), **Then** cada entrada de execução no documento exportado inclui a avaliação real (nota, justificativa) em vez do proxy ingênuo.
3. **Given** um benchmark cujas execuções ainda não foram avaliadas, **When** o usuário compara ou exporta esse benchmark, **Then** a ausência de avaliação é sinalizada explicitamente (nunca um valor zerado ou inventado) — mesmo padrão já usado para dados indisponíveis em US-19/US-21.

---

### Edge Cases

- Um benchmark sem nenhuma execução elegível (nenhum gabarito cadastrado em nenhum prompt, ou nenhuma execução concluída) pode ser "avaliado" sem erro — o resultado é uma lista vazia de avaliações, com o motivo (sem gabarito / sem execução concluída) explícito por execução ignorada.
- Um benchmark inexistente retorna erro claro, tanto ao disparar quanto ao consultar avaliações.
- Repetir a avaliação de um benchmark já avaliado antes mantém o histórico (FR-008) — a comparação/exportação (US-21/US-19) sempre usam a avaliação mais recente por execução, nunca uma antiga por engano.
- Por padrão, repetir a avaliação nunca reprocessa execuções já avaliadas (evita custo desnecessário) — só faz isso quando o usuário pede explicitamente reavaliação forçada (FR-012).
- Um prompt multimodal com gabarito cadastrado é avaliado da mesma forma que um prompt textual — a comparação é sempre feita sobre o texto gerado pelo modelo.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema DEVE permitir que o usuário dispare, através de uma ação separada e explícita, a avaliação de qualidade das respostas já coletadas de um benchmark — nunca automaticamente, e nunca de forma síncrona dentro da medição de tempo da inferência (RNF-01).
- **FR-002**: Por padrão, para cada execução elegível (status concluído E prompt com gabarito cadastrado) que AINDA NÃO tem nenhuma avaliação registrada, o sistema DEVE comparar a resposta gerada pelo modelo com o gabarito através de um único juiz de IA, e persistir a nota/avaliação e a justificativa resultante. Execuções elegíveis que já têm avaliação são mantidas como estão nesse modo padrão — não são reprocessadas (FR-012 cobre a reavaliação forçada).
- **FR-003**: Execuções cujo prompt não tem gabarito cadastrado DEVEM ser marcadas claramente como "sem gabarito disponível" e não avaliadas — nunca tratadas como erro nem bloqueando a avaliação das demais.
- **FR-004**: Execuções que não estão com status concluído (falha, timeout, pulada, pendente) DEVEM ser marcadas claramente como não-avaliáveis por esse motivo — nunca tratadas como erro.
- **FR-005**: O sistema DEVE recusar a solicitação de avaliação com uma mensagem clara quando o acesso ao juiz de IA não está configurado — nunca prosseguir silenciosamente ou fingir que avaliou.
- **FR-006**: Uma falha na avaliação de uma execução individual (erro de comunicação com o juiz, resposta inválida) NÃO DEVE impedir a avaliação das demais execuções elegíveis da mesma solicitação — a falha é reportada isoladamente, por execução.
- **FR-007**: O sistema DEVE persistir os resultados da avaliação (nota, justificativa, motivo de não-avaliação quando aplicável) de forma que possam ser consultados posteriormente sem exigir uma nova chamada ao juiz de IA.
- **FR-008**: Ao disparar uma nova avaliação para um benchmark que já foi avaliado antes, o sistema DEVE manter a avaliação anterior de cada execução como histórico — uma nova chamada NUNCA apaga/sobrescreve um registro de avaliação já existente, ela adiciona um novo. Para qualquer consumidor que precise de "a" nota de uma execução (consulta em FR-007, integração com US-19/US-21 em FR-010), o sistema DEVE usar deterministicamente a avaliação mais recente (por data/hora de avaliação) daquela execução como a avaliação corrente — o histórico completo continua disponível para quem quiser consultá-lo.
- **FR-009**: A própria solicitação de avaliação (a ação explícita do usuário ao disparar FR-001) É a "ação explícita do usuário" exigida pela RNF-06 para justificar o envio de dados a um serviço externo — nenhuma configuração/flag adicional é exigida para autorizar isso.
- **FR-010**: Esta US TAMBÉM DEVE atualizar a comparação entre benchmarks (US-21) e a exportação de resultados (US-19), já implementadas, para que ambas passem a refletir a avaliação real feita pelo juiz de IA (a mais recente por execução, FR-008) em vez do proxy de qualidade ingênuo hoje usado por elas. Quando uma execução ainda não tem nenhuma avaliação registrada, a comparação/exportação DEVEM indicar isso claramente (ausência explícita) — nunca inventar/zerar um valor.
- **FR-011**: O sistema DEVE tornar o proxy de qualidade ingênuo hoje existente (comparação simples de sobreposição de texto) sem efeito depois desta US — a nota de qualidade reportada em qualquer lugar do sistema (avaliação em si, US-19, US-21) passa a vir exclusivamente do juiz de IA.
- **FR-012**: O sistema DEVE aceitar, na mesma ação de disparar avaliação (FR-001), um parâmetro explícito opcional de reavaliação forçada — quando presente, execuções elegíveis que já têm avaliação registrada TAMBÉM são reprocessadas pelo juiz de IA (o resultado se soma ao histórico, FR-008, nunca substitui); quando ausente (padrão), essas execuções são ignoradas — só as ainda sem nenhuma avaliação são processadas (FR-002).

### Key Entities *(include if feature involves data)*

- **Avaliação de Resposta**: nova entidade, associada a uma execução já existente — nota/veredito, justificativa textual, identificação do juiz usado, quando foi avaliada. Uma execução pode ter várias avaliações ao longo do tempo (histórico, FR-008); a mais recente é sempre a corrente para qualquer consumidor. Não existe antes desta US.
- **Execução (Execution)**: entidade já existente — a resposta gerada e o status (concluída ou não) determinam a elegibilidade para avaliação.
- **Prompt (TextPrompt/MultimodalPrompt)**: entidade já existente — o campo de resposta esperada (gabarito) já existe desde a feature 006c e é reaproveitado integralmente, sem mudança de estrutura.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário consegue avaliar todas as execuções elegíveis de um benchmark concluído com uma única ação, sem precisar avaliar resposta por resposta manualmente.
- **SC-002**: 100% das execuções elegíveis que ainda não tinham avaliação (ou, em modo de reavaliação forçada, 100% das elegíveis) recebem uma avaliação persistida após uma solicitação de avaliação bem-sucedida; 100% das inelegíveis aparecem marcadas com o motivo — nenhuma execução fica ambígua (nem avaliada, nem explicitamente ignorada).
- **SC-003**: Consultar avaliações já feitas não gera nenhuma nova chamada externa nem novo custo.
- **SC-004**: Nenhum dado de resposta é enviado a um serviço externo sem que o usuário tenha explicitamente disparado a avaliação daquele benchmark.
- **SC-005**: Depois de avaliado, um benchmark mostra a mesma nota de qualidade real tanto na comparação com outro benchmark (US-21) quanto na exportação em JSON (US-19) — sem divergência entre os dois.

## Assumptions

- A avaliação cobre todas as execuções elegíveis de uma vez (todas as repetições com gabarito e status concluído) — não há amostragem nesta US; estratégia de amostragem/custo para benchmarks muito grandes fica para decisão futura, fora de escopo.
- A chave de acesso ao juiz de IA é fornecida pelo usuário via configuração de ambiente do backend (mesmo padrão já usado para as demais configurações sensíveis do projeto) — não há tela/endpoint para gerenciar essa chave nesta US.
- O formato exato da nota (escala numérica, categorias de veredito) e da justificativa é uma decisão de implementação, não uma escolha de produto — será definido no planejamento técnico, documentado nos artefatos de design.
- Prompts multimodais são avaliados pela mesma via — a entrada de imagem em si não é reenviada ao juiz, só o texto gerado pelo modelo é comparado ao gabarito.
- Esta US é estritamente backend — nenhuma tela nova, nenhum componente visual (o botão "avaliar respostas" mencionado nas discussões de arquitetura é a metáfora de UX que justifica o desenho da API, não uma entrega desta US).
