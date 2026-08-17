# Feature Specification: Prompts Reutilizáveis (Biblioteca com Cópia por Benchmark)

**Feature Branch**: `feature-13b-Separar_Cold_Start_De_Warm_Inference` (por decisão do usuário — trabalho continua na branch em uso, não numa branch dedicada; ver Assumptions)

**Created**: 2026-08-17

**Status**: Draft

**Input**: User description: "Prompts Reutilizáveis e Imutáveis (extensão/refatoração da US-06, decisão de projeto — não é US oficial do backlog). Hoje TextPrompt tem uma FK direta pra BenchmarkConfig (benchmark_config, on_delete=CASCADE, unique_together=['label','benchmark_config']) — um prompt pertence a exatamente um benchmark, criado sempre em conjunto (nested) na criação do benchmark; não existe endpoint de edição de prompt hoje. Quero: (1) Prompt virar uma entidade própria (tabela separada), reutilizável entre múltiplos benchmarks — relação muitos-para-muitos em vez de FK 1-para-1 com um benchmark específico; (2) Uma vez que um prompt está associado a pelo menos um benchmark, ele fica imutável (não pode ser editado in-place) — para mudar o conteúdo do texto/resposta esperada, o usuário clona o prompt (cria uma cópia independente) e associa a cópia aonde precisar, preservando o prompt original intacto para os benchmarks que já o usam."

## Clarifications

### Session 2026-08-17

- Q: Depois de criado, a lista de prompts de um benchmark poderia ser alterada (prompts removidos/adicionados) — o que levantava a pergunta de se um prompt desassociado de todos os benchmarks voltaria a ficar editável (risco: `Execution.prompt` é uma FK direta, não uma cópia — se o prompt "destravasse" e fosse editado, execuções antigas exibiriam retroativamente um conteúdo diferente do que foi realmente testado)? → A: A pergunta ficou obsoleta — o modelo desejado é diferente do que a Input original descrevia. A biblioteca de prompts **nunca trava**: é sempre editável e excluível, a qualquer momento, independente de quantos benchmarks já a usaram. Cada benchmark, ao escolher um prompt da biblioteca, recebe uma **cópia independente** do conteúdo naquele momento. Não existe "imutabilidade por associação" nem necessidade de clonar pra editar — editar ou excluir um prompt na biblioteca nunca afeta cópias já feitas por benchmarks anteriores. Esse é o mecanismo que sustenta a tela de gerência de prompts do frontend, que precisa poder editar/excluir livremente.
- Q: A cópia que um benchmark guarda deve manter alguma referência de rastreabilidade ao prompt de origem na biblioteca — e essa referência deve impedir a exclusão do prompt original? → A: A cópia mantém uma referência informativa e não-vinculante ao prompt de origem (para rastreabilidade — "este benchmark usou uma cópia deste prompt da biblioteca"). Excluir o prompt original da biblioteca **não é bloqueado** por essa referência; ela simplesmente fica vazia/nula quando isso acontece.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Gerenciar a biblioteca de prompts livremente (Priority: P1)

O usuário mantém uma biblioteca de prompts (cenários de teste) independente de qualquer benchmark específico — criando, editando e excluindo prompts a qualquer momento, sem nenhuma restrição baseada em quantos benchmarks já usaram aquele conteúdo. É essa capacidade que sustenta a tela de gerência de prompts do frontend.

**Why this priority**: É o requisito que motivou toda a mudança — sem uma biblioteca de verdade livre de trava, não há "tela de gerência" possível, e as demais User Stories (reuso, proteção de benchmarks antigos) não têm sobre o que operar.

**Independent Test**: Criar um prompt na biblioteca; editá-lo múltiplas vezes; excluí-lo. Em nenhum momento a operação é bloqueada, independente de o prompt já ter sido usado por algum benchmark ou não.

**Acceptance Scenarios**:

1. **Given** um prompt qualquer na biblioteca, **When** o usuário edita seu texto ou resposta esperada, **Then** a edição é aceita, mesmo que esse prompt já tenha sido usado por um ou mais benchmarks anteriormente.
2. **Given** um prompt qualquer na biblioteca, **When** o usuário o exclui, **Then** a exclusão é aceita, mesmo que esse prompt já tenha sido usado por um ou mais benchmarks anteriormente.
3. **Given** um prompt multimodal (com imagem) na biblioteca, **When** o usuário edita ou exclui esse prompt, **Then** a mesma ausência de restrição se aplica.

---

### User Story 2 - Reaproveitar um prompt da biblioteca ao montar um benchmark (Priority: P1)

Ao criar um benchmark, o usuário escolhe prompts já existentes na biblioteca para compor os cenários de teste, em vez de redigitar o conteúdo — o sistema copia o conteúdo escolhido para o benchmark no momento da criação.

**Why this priority**: É o valor de reuso central da mudança — sem isso, a biblioteca (User Story 1) existiria mas não teria utilidade prática na montagem de benchmarks.

**Independent Test**: Criar um prompt na biblioteca; criar um benchmark escolhendo esse prompt; verificar que o benchmark passa a ter seu próprio prompt com o mesmo conteúdo, sem precisar digitar nada de novo.

**Acceptance Scenarios**:

1. **Given** um prompt existente na biblioteca, **When** o usuário monta um benchmark novo e o escolhe entre os disponíveis, **Then** o benchmark passa a ter sua própria cópia do conteúdo daquele prompt.
2. **Given** um prompt da biblioteca escolhido por dois benchmarks diferentes, **When** os dois benchmarks são consultados, **Then** cada um exibe sua própria cópia, com o mesmo conteúdo que o prompt da biblioteca tinha no momento em que cada um foi criado.
3. **Given** a criação de um benchmark, **When** o usuário não encontra um prompt existente adequado, **Then** ainda é possível criar um prompt novo diretamente nesse fluxo — esse prompt novo passa a existir na biblioteca também, disponível para reuso futuro (não fica restrito a esse benchmark).

---

### User Story 3 - Editar ou excluir um prompt na biblioteca nunca afeta benchmarks que já o usaram (Priority: P1)

Depois que um benchmark é criado com uma cópia de um prompt, qualquer edição ou exclusão posterior desse prompt na biblioteca não altera, de forma alguma, o conteúdo que aquele benchmark (e suas execuções) já possui.

**Why this priority**: É a garantia de integridade que torna a User Story 1 (biblioteca sempre editável) segura de usar — sem ela, editar a biblioteca livremente corromperia retroativamente benchmarks/execuções antigas. Junto das User Stories 1 e 2, forma o mínimo entregável desta mudança.

**Independent Test**: Criar um prompt, usá-lo num benchmark A; editar o prompt na biblioteca; consultar o benchmark A e confirmar que ele ainda exibe o conteúdo de antes da edição. Excluir o prompt da biblioteca e confirmar que o benchmark A continua funcionando normalmente.

**Acceptance Scenarios**:

1. **Given** um benchmark criado com uma cópia de um prompt da biblioteca, **When** o prompt original na biblioteca é editado depois, **Then** o conteúdo exibido pelo benchmark permanece exatamente o que era no momento da cópia, sem refletir a edição.
2. **Given** um benchmark criado com uma cópia de um prompt da biblioteca, **When** o prompt original é excluído da biblioteca depois, **Then** o benchmark e suas execuções continuam funcionando normalmente, sem erro e sem perda de conteúdo.
3. **Given** um benchmark com execuções já concluídas usando uma cópia de um prompt, **When** o prompt original da biblioteca é editado ou excluído, **Then** os resultados dessas execuções (incluindo o texto do prompt que foi de fato testado) permanecem inalterados.

---

### User Story 4 - Consultar a biblioteca de prompts disponíveis (Priority: P2)

Ao montar um benchmark (ou simplesmente para gerenciar a biblioteca), o usuário quer listar/buscar os prompts já cadastrados.

**Why this priority**: Torna o reuso (User Story 2) e a gerência (User Story 1) descobríveis na prática — mas é um complemento de usabilidade sobre uma capacidade que já existe funcionalmente sem ela, por isso P2.

**Independent Test**: Com vários prompts cadastrados na biblioteca, consultar a lista e verificar que todos aparecem, independentemente de já terem sido usados por algum benchmark ou não.

**Acceptance Scenarios**:

1. **Given** prompts cadastrados na biblioteca, alguns já usados por benchmarks e outros não, **When** o usuário consulta a biblioteca, **Then** todos aparecem na lista, sem distinção obrigatória de estado (já que nenhum fica bloqueado por ter sido usado).

---

### Edge Cases

- O que acontece se o usuário editar um prompt na biblioteca enquanto um benchmark está no meio da execução usando uma cópia dele? Não afeta a execução em andamento — ela já está operando sobre a cópia própria do benchmark, independente da biblioteca.
- O que acontece ao excluir um prompt da biblioteca que já foi copiado por vários benchmarks diferentes? Nada quebra nos benchmarks existentes — cada cópia continua existindo normalmente; a referência informativa de rastreabilidade de cada cópia (Clarifications) fica vazia.
- Dois prompts diferentes na biblioteca podem ter o mesmo rótulo? Sim — rótulo não precisa ser único na biblioteca. A regra de rótulo único continua existindo apenas entre as cópias de um mesmo benchmark (mesma garantia de hoje).
- O que acontece com um prompt multimodal (com imagem) ao ser escolhido da biblioteca para um benchmark? A cópia inclui a imagem e demais dados multimodais, com a mesma independência de conteúdo textual.
- O que acontece com benchmarks e execuções já existentes antes desta mudança? Nenhuma migração é necessária sobre eles — seus prompts (cópias) continuam existindo exatamente como estão. A biblioteca é uma estrutura nova, adicionada ao lado; prompts hoje existentes também passam a ter uma entrada correspondente na biblioteca, disponíveis para reuso a partir de agora (Assumptions).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir criar um prompt na biblioteca, independente de qualquer benchmark.
- **FR-002**: O sistema MUST permitir editar o conteúdo (texto, resposta esperada, dados de imagem) de um prompt da biblioteca a qualquer momento, sem nenhuma restrição baseada em quantos benchmarks já o usaram.
- **FR-003**: O sistema MUST permitir excluir um prompt da biblioteca a qualquer momento, mesmo que benchmarks anteriores já tenham copiado seu conteúdo.
- **FR-004**: Ao criar um benchmark, o sistema MUST permitir escolher, entre os prompts existentes na biblioteca, quais compõem os cenários de teste desse benchmark.
- **FR-005**: Ao escolher um prompt da biblioteca para um benchmark, o sistema MUST criar uma cópia independente do conteúdo daquele prompt no momento da escolha, pertencente exclusivamente a esse benchmark.
- **FR-006**: Editar um prompt da biblioteca MUST NUNCA alterar o conteúdo de nenhuma cópia já criada por benchmarks anteriores.
- **FR-007**: Excluir um prompt da biblioteca MUST NUNCA afetar benchmarks nem execuções que já possuem uma cópia do seu conteúdo.
- **FR-008**: O sistema MUST continuar permitindo criar um prompt novo digitando o conteúdo diretamente no fluxo de criação de um benchmark; esse prompt novo MUST também passar a existir na biblioteca, disponível para reuso futuro — não ficando restrito exclusivamente a esse benchmark.
- **FR-009**: O sistema MUST permitir consultar (listar/buscar) todos os prompts da biblioteca, independentemente de já terem sido usados por algum benchmark.
- **FR-010**: Cada cópia de prompt pertencente a um benchmark MUST manter uma referência informativa (não vinculante) ao prompt da biblioteca que a originou, quando aplicável — a exclusão do prompt original da biblioteca NÃO MUST ser impedida por essa referência; ela apenas fica vazia quando isso acontece.
- **FR-011**: O sistema MUST preservar, para todo benchmark e execução já existentes antes desta mudança, exatamente o mesmo conteúdo de prompt que tinham antes — sem exigir nenhuma migração de dado sobre eles além da adição da estrutura nova de biblioteca.
- **FR-012**: Prompts já existentes (criados antes desta mudança) MUST passar a existir também como prompts da biblioteca, disponíveis para reuso, preservando intacta a cópia que já estava associada ao seu benchmark original.
- **FR-013**: O sistema MUST manter, entre as cópias de prompt de um mesmo benchmark, a regra de rótulo único já existente hoje (dois prompts do mesmo benchmark não podem ter o mesmo rótulo) — essa regra MUST NOT se aplicar à biblioteca (rótulos podem se repetir livremente entre prompts da biblioteca).
- **FR-014**: A criação/edição/exclusão de prompts da biblioteca, e a cópia para um benchmark, MUST se aplicar igualmente a cenários textuais e multimodais.

### Key Entities

- **Prompt da Biblioteca**: um cenário de teste (texto, resposta esperada opcional, dados de imagem quando multimodal) gerenciado de forma independente — sempre editável e excluível, sem nenhuma trava baseada em uso. É a fonte reutilizável a partir da qual benchmarks são montados.
- **Prompt do Benchmark (cópia)**: o conteúdo de um prompt efetivamente usado por um benchmark — criado como cópia independente no momento em que um prompt da biblioteca é escolhido (ou digitado na hora). Pertence exclusivamente a um benchmark, nunca é alterado depois de criado, e carrega uma referência informativa opcional (não vinculante) ao prompt da biblioteca que o originou.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário consegue montar um benchmark escolhendo prompts existentes da biblioteca sem redigitar nenhum conteúdo.
- **SC-002**: Editar ou excluir um prompt da biblioteca nunca altera o conteúdo exibido por nenhum benchmark (ou resultado de execução) que já possui uma cópia dele — 100% dos casos.
- **SC-003**: Um usuário consegue criar, editar e excluir prompts na biblioteca livremente a qualquer momento, sem receber nenhum bloqueio baseado em uso por benchmarks.
- **SC-004**: Após a migração desta mudança, 100% dos benchmarks e execuções pré-existentes continuam exibindo exatamente o mesmo conteúdo de prompt que exibiam antes, e 100% dos prompts pré-existentes passam a estar disponíveis na biblioteca para reuso.
- **SC-005**: Excluir um prompt da biblioteca já usado por benchmarks anteriores não produz nenhum erro nem efeito colateral visível nesses benchmarks.

## Assumptions

- Criar um prompt novo digitando o conteúdo diretamente no fluxo de criação de um benchmark (FR-008) também cria uma entrada correspondente na biblioteca — não existe mais um caminho onde um prompt "só existe" dentro de um benchmark sem estar também disponível pra reuso depois. Isso unifica os dois fluxos (escolher da biblioteca / criar na hora) numa única fonte de verdade.
- A migração desta mudança (FR-012) faz um backfill: para cada prompt hoje existente (já associado a um benchmark), uma entrada equivalente é criada na biblioteca, e a cópia já existente passa a referenciar essa nova entrada (Clarifications, referência informativa). Nenhum conteúdo é duplicado incorretamente nem perdido.
- Rótulo (label) não precisa ser único na biblioteca — só entre as cópias de um mesmo benchmark (FR-013), preservando a regra que já existe hoje.
- A operação de "clonar um prompt" da descrição original deixou de ser necessária como mecanismo central: como a biblioteca nunca trava (Clarifications), editar diretamente já resolve o caso de uso que a clonagem tentava viabilizar. Duplicar um prompt da biblioteca como ponto de partida pra um novo (conveniência opcional) fica fora do escopo desta mudança — pode ser um refinamento futuro independente.
- Esta mudança é de escopo backend (modelo de dados + API) — a tela de gerência de prompts no frontend (motivadora desta mudança) consome essa API, mas sua interface visual está fora do escopo desta spec, consistente com o papel do usuário no projeto (não mexe com frontend).
