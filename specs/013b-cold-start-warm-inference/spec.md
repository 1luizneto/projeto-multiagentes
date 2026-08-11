# Feature Specification: Separar Cold Start de Warm Inference

**Feature Branch**: `013b-cold-start-warm-inference`

**Created**: 2026-08-11

**Status**: Draft

**Input**: User description: "US-13b — Separar cold start de warm inference. Como sistema, quero separar a medição de cold start da de warm inference, para refletir cenários edge distintos. Critérios de aceitação (Backlog Edge AI PDF, EP-03/US-13b): (1) A primeira inferência (modelo não residente) é medida como cold start; (2) As execuções de warm-up iniciais são descartadas das estatísticas principais; (3) O keep_alive é gerenciado para controlar a residência do modelo na RAM; (4) Cold start e warm inference aparecem separados nos resultados."

## Clarifications

### Session 2026-08-11

- Q: Uma célula com N execuções configuradas: o cold start deve consumir uma das N repetições (sobrando N-1 amostras warm), ou o sistema deve rodar uma repetição extra além de N especificamente pra garantir N amostras warm completas? → A: Cold start consome uma das N repetições configuradas — o sistema não roda nenhuma execução extra além de N; a amostra warm de uma célula com N repetições tem, no caso comum, N-1 execuções.
- Q: Quando a execução troca de um modelo pra outro dentro do mesmo container restrito do perfil, o sistema deve descarregar explicitamente o modelo anterior antes de carregar o novo, ou pode confiar no timeout padrão de residência (keep_alive) do runtime? → A: Descarregar explicitamente o modelo anterior antes de trocar — evita os dois modelos ocuparem RAM ao mesmo tempo durante a transição, especialmente relevante em perfis de hardware restritos (ex.: 2cpu-2gb), prevenindo OOM evitável na troca de modelo.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Identificar a primeira inferência de cada modelo como cold start (Priority: P1)

Hoje todas as repetições de uma célula (modelo × perfil × prompt) são tratadas exatamente da mesma forma, mas a primeira vez que um modelo é chamado dentro do container restrito do perfil ele ainda não está carregado em memória — essa chamada paga um custo de carregamento que as chamadas seguintes não pagam. O sistema precisa reconhecer essa primeira chamada de cada modelo como "cold start" e todas as chamadas seguintes desse mesmo modelo, enquanto ele permanece residente, como "warm inference".

**Why this priority**: É o núcleo do valor da US — sem identificar corretamente qual execução é cold e qual é warm, nenhuma das outras user stories (descartar da estatística, gerenciar residência, exibir separado) tem uma base confiável para se apoiar.

**Independent Test**: Rodar um benchmark com uma célula de N≥2 repetições para um único modelo em um único perfil; verificar que exatamente a primeira execução processada para aquele modelo é marcada como cold start e as demais como warm.

**Acceptance Scenarios**:

1. **Given** um modelo que ainda não foi chamado dentro do container restrito do perfil atual, **When** a primeira inferência desse modelo é executada com sucesso, **Then** essa execução é marcada como cold start.
2. **Given** um modelo que já teve uma inferência de cold start bem-sucedida dentro do mesmo container restrito, **When** uma nova inferência desse mesmo modelo é executada, **Then** essa execução é marcada como warm inference.
3. **Given** um benchmark com dois modelos distintos no mesmo perfil, **When** a execução alterna de um modelo para o outro, **Then** a primeira inferência do segundo modelo também é marcada como cold start, mesmo que o primeiro modelo já tivesse warm inferences registradas.

---

### User Story 2 - Excluir cold start das estatísticas principais (Priority: P1)

Um único evento de cold start, por ser sistematicamente mais lento, distorce a mediana/latência típica reportada para uma célula se for misturado com as execuções warm. O usuário que está comparando modelos por velocidade de inferência precisa que essa distorção seja removida das estatísticas principais, mantendo o dado do cold start disponível separadamente para quem quiser analisar o custo de carregamento.

**Why this priority**: É um critério de aceitação explícito da US e o motivo de negócio central por trás dela ("refletir cenários edge distintos") — sem isso, a US1 sozinha apenas rotula os dados sem entregar o valor prometido. Fica no mesmo nível de prioridade da US1 porque as duas juntas formam o mínimo entregável da US-13b.

**Independent Test**: Rodar um benchmark com N≥3 repetições para uma célula; consultar as estatísticas agregadas de latência dessa célula e verificar que o valor de cold start não influencia mediana/IQR/p95, e que a execução de cold start continua consultável individualmente.

**Acceptance Scenarios**:

1. **Given** uma célula com 1 execução de cold start e N-1 execuções warm, **When** as estatísticas agregadas de latência dessa célula são calculadas, **Then** apenas as execuções warm entram no cálculo.
2. **Given** uma célula cuja única execução é a de cold start (ex.: N=1), **When** as estatísticas agregadas de latência são consultadas, **Then** o sistema indica que não há amostras warm suficientes para essa célula, em vez de apresentar a métrica de cold start disfarçada de estatística principal.

---

### User Story 3 - Gerenciar a residência do modelo em memória (keep_alive) (Priority: P2)

Sem controle explícito sobre quanto tempo um modelo permanece carregado entre chamadas, um intervalo de tempo entre duas repetições da mesma célula pode fazer o modelo ser descarregado da memória, transformando o que deveria ser uma warm inference em um cold start disfarçado — contaminando a separação que as US1/US2 dependem.

**Why this priority**: É um pré-requisito técnico para que a classificação cold/warm feita na US1 seja confiável ao longo de toda a bateria de execuções da célula, mas o valor observável pelo usuário já está coberto pelas US1/US2; por isso fica em P2 — reforça a garantia, mas o comportamento correto no caminho feliz (chamadas em sequência rápida) já funciona sem ele.

**Independent Test**: Rodar duas inferências do mesmo modelo com um intervalo de tempo entre elas maior do que o tempo padrão de residência em memória do runtime de inferência; verificar que a segunda inferência ainda é tratada como warm (o modelo continuou residente), e que a residência é liberada quando o perfil termina de usar aquele modelo.

**Acceptance Scenarios**:

1. **Given** uma célula com múltiplas repetições do mesmo modelo, **When** as repetições são executadas ao longo do processamento do perfil, **Then** o sistema mantém o modelo residente em memória entre uma repetição e a seguinte, independentemente do intervalo de tempo entre elas.
2. **Given** que todas as células de um modelo em um perfil já foram processadas, **When** a execução passa para o próximo modelo do mesmo perfil, **Then** o sistema descarrega explicitamente o modelo anterior da memória antes de iniciar o carregamento do novo modelo, evitando que os dois modelos fiquem residentes ao mesmo tempo em um perfil de hardware restrito, e a próxima inferência do modelo novo é tratada como cold start.

---

### User Story 4 - Consultar cold start e warm inference separados nos resultados (Priority: P2)

O usuário quer conseguir olhar o relatório de uma célula e ver claramente qual execução foi cold start e quais foram warm, sem precisar inferir isso a partir de outros campos (como ordem de criação ou tempo de resposta anormalmente alto).

**Why this priority**: É a superfície visível do trabalho feito nas US1/US2 — importante para a usabilidade do relatório, mas depende inteiramente delas já existirem; não entrega valor novo por si só.

**Independent Test**: Rodar um benchmark com uma célula de N≥2 repetições; consultar o resultado dessa célula e verificar que cada execução individual expõe se é cold start ou warm inference, e que a distinção também aparece resumida (ex.: quantas execuções de cada tipo).

**Acceptance Scenarios**:

1. **Given** uma célula já processada com execuções cold e warm, **When** o usuário consulta o resultado detalhado dessa célula, **Then** cada execução individual indica claramente sua categoria (cold start ou warm inference).

---

### Edge Cases

- O container restrito do perfil é recriado no meio da execução (por OOM ou timeout — US-12): a próxima execução de um modelo que já tinha tido cold start antes do reinício volta a ser tratada como cold start, pois o modelo saiu de memória junto com o container anterior.
- Uma célula tem N=1 (execução única): essa execução é cold start; não existe warm inference para essa célula, e as estatísticas principais dessa célula não têm amostra (ver US2, Cenário 2).
- A primeira inferência de um modelo falha (timeout, OOM, erro genérico) antes de completar: como o modelo nunca chegou a ser carregado com sucesso, a próxima tentativa desse mesmo modelo continua sendo tratada como cold start, não como warm.
- Uma célula é pulada por incompatibilidade (multimodal em modelo texto, status `SKIPPED` da US-12): não é classificada nem como cold start nem como warm, e não participa da contagem de nenhuma das duas categorias.
- Dois perfis de hardware distintos no mesmo benchmark usam o mesmo modelo: cada perfil tem seu próprio container restrito, então o mesmo modelo tem uma inferência de cold start independente em cada perfil.
- O descarregamento explícito do modelo anterior (FR-004a) falha ao trocar de modelo: o sistema registra a falha e segue para o novo modelo mesmo assim (best-effort, ver Assumptions); a classificação cold start do novo modelo não é afetada por essa falha, mas o risco de OOM na troca deixa de estar mitigado nesse caso específico.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST identificar a primeira inferência bem-sucedida de cada modelo, dentro do ciclo de vida do container restrito do perfil em que está rodando, como cold start.
- **FR-002**: O sistema MUST identificar todas as inferências bem-sucedidas subsequentes do mesmo modelo, enquanto ele permanece no mesmo ciclo de vida do container restrito, como warm inference.
- **FR-003**: O sistema MUST reclassificar como cold start a próxima inferência de um modelo sempre que o container restrito do perfil for recriado (por qualquer motivo, incluindo os reinícios por OOM/timeout já tratados pela US-12), mesmo que esse modelo já tivesse warm inferences registradas antes do reinício.
- **FR-004**: O sistema MUST gerenciar explicitamente a residência do modelo em memória (parâmetro `keep_alive` do runtime de inferência) de forma que o intervalo de tempo entre repetições consecutivas da mesma célula não descarregue o modelo indevidamente e produza um cold start espúrio.
- **FR-004a**: O sistema MUST tentar descarregar explicitamente o modelo da memória ao terminar de processar todas as células de um modelo em um perfil, antes de iniciar o carregamento do próximo modelo desse mesmo perfil, para reduzir o risco de um OOM evitável em perfis de hardware restritos durante a troca. Essa tentativa é best-effort: se o descarregamento falhar, o sistema MUST registrar a falha (log estruturado) e MUST seguir para o próximo modelo mesmo assim, em vez de bloquear o processamento da célula seguinte — o risco residual de os dois modelos ficarem brevemente residentes ao mesmo tempo nesse cenário de falha é aceito (ver Assumptions), e não é coberto por retry automático nesta US.
- **FR-005**: O sistema MUST registrar, para cada execução, se ela foi cold start ou warm inference, e essa informação MUST estar disponível na consulta dos resultados de cada célula.
- **FR-006**: O sistema MUST excluir as execuções marcadas como cold start do cálculo das estatísticas agregadas principais de latência de uma célula (a amostra estatística principal é composta apenas por warm inference).
- **FR-006a**: O sistema MUST NOT executar nenhuma repetição além das N configuradas (US-07) só para compensar a execução de cold start descartada — o cold start consome uma das N repetições da célula, deixando a amostra warm com N-1 execuções no caso comum (célula sem falhas).
- **FR-007**: O sistema MUST manter a execução de cold start consultável individualmente (não descartar o dado — apenas excluí-lo da agregação estatística principal).
- **FR-008**: Quando uma célula não tiver nenhuma execução warm (ex.: N=1, ou todas as repetições além da primeira falharam), o sistema MUST sinalizar a ausência de amostra warm suficiente para essa célula, em vez de apresentar um valor de cold start como se fosse a estatística principal.
- **FR-009**: Execuções com status `FAILED`, `TIMEOUT` ou `SKIPPED` (categorias já tratadas pela US-12) MUST NOT ser contadas como cold start nem como warm inference.

### Key Entities

- **Execução (Execution)**: entidade já existente que representa uma repetição individual de uma célula (modelo × perfil × prompt × tentativa); passa a carregar também a informação de qual categoria de residência (cold start ou warm inference) essa repetição teve.
- **Estatísticas agregadas da célula**: resumo (mediana/IQR/p95 de latência, já usado no relatório de resultados) calculado por célula; passa a ser calculado apenas sobre a subcategoria warm inference dessa célula.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em qualquer célula com N≥2 repetições executadas com sucesso, exatamente uma execução por ciclo de vida de container é identificada como cold start, e todas as demais do mesmo modelo nesse ciclo como warm inference.
- **SC-002**: 100% das estatísticas agregadas de latência exibidas ao usuário são compostas exclusivamente por execuções warm — nenhuma medição de cold start contamina mediana/IQR/p95.
- **SC-003**: Para toda célula executada com sucesso, o usuário consegue identificar a categoria (cold start ou warm) de cada execução individual sem precisar inferir isso a partir de outros dados.
- **SC-004**: Após um reinício do container restrito do perfil (por OOM ou timeout), a execução seguinte do modelo afetado é reclassificada como cold start em 100% dos casos observados.

## Assumptions

- **Escopo do ciclo de vida "cold"**: hoje um único container restrito é criado por perfil de hardware e reaproveitado para todas as células desse perfil (todos os modelos, prompts e repetições), sendo recriado apenas em caso de falha (OOM/timeout, US-12). Cold start é, portanto, definido por modelo dentro de cada ciclo de vida desse container — não por modelo × perfil de forma global nem por célula individual. Essa é a leitura mais direta do critério "modelo não residente" do backlog, dado o comportamento de container já implementado pela US-10/US-11b.
- **Uma única execução de cold start por ciclo de vida**: o backlog descreve "a primeira inferência" (singular) como cold start; a leitura adotada é que existe exatamente uma execução de cold start por modelo por ciclo de vida de container, não um número configurável de repetições de aquecimento a descartar.
- **Ordem de processamento das células**: a ordem em que as repetições de um modelo são processadas dentro de um perfil já agrupa naturalmente todas as repetições do mesmo modelo antes de trocar para o próximo modelo (comportamento já existente desde a US-10) — a US-13b depende dessa ordem para que a classificação cold/warm por "primeira chamada do modelo" seja coerente, mas não precisa alterá-la.
- **Regressão pré-existente em `BenchmarkConfig`**: o `main` do repositório está atualmente com uma regressão que impede qualquer execução real de benchmark (`BenchmarkConfig.timeout_seconds` referenciado no código de execução, mas nunca declarado como campo do model — só existe como coluna de migration). Por decisão do usuário, a correção dessa regressão faz parte do escopo de implementação desta feature, já que é um pré-requisito para conseguir exercitar e testar o comportamento de cold start/warm inference em uma execução real.
- **Chamadas multimodais**: o mesmo tratamento de cold start/warm inference se aplica a chamadas multimodais (modelo vision-language), já que ambas carregam o modelo no runtime de inferência da mesma forma.
- **Consumidores das estatísticas principais**: esta feature garante que a agregação de latência por célula exclua cold start; a forma final de apresentação dessas estatísticas (mediana/IQR/p95 completos, testes estatísticos entre modelos) é aprofundada pela US-20/US-20b — aqui só é exigido que a base de dados usada por essas agregações já exclua cold start corretamente.
- **Risco residual do descarregamento explícito (FR-004a)**: o descarregamento é best-effort — se a chamada de descarregamento falhar (ex.: erro de rede pontual com o Ollama do container), o sistema segue para o próximo modelo mesmo assim, em vez de bloquear/retentar. Nesse cenário de falha específico, os dois modelos podem ficar brevemente residentes ao mesmo tempo, reintroduzindo o risco de OOM que o FR-004a existe para reduzir (não eliminar). Esse risco residual é aceito nesta US: um OOM resultante já seria capturado pelo mecanismo de reinício de container da US-12 (FR-003 desta US garante a reclassificação correta como cold start depois disso). Tornar o descarregamento uma garantia rígida (bloquear/retentar até confirmar sucesso) fica fora de escopo — seria uma decisão de produto separada, não uma correção de bug.
