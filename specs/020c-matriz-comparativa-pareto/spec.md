# Feature Specification: Matriz Comparativa e Fronteira de Pareto (Dados)

**Feature Branch**: `020c-matriz-comparativa-pareto`

**Created**: 2026-08-21

**Status**: Draft

**Input**: User description: "US-20c do backlog (EP-05): Como usuário, quero visualizar a matriz comparativa e a fronteira de Pareto (latência × qualidade × recurso), para identificar trade-offs. Critérios de aceite oficiais: a matriz comparativa exibe as métricas-chave por modelo × perfil; há um gráfico de fronteira de Pareto cruzando ao menos dois eixos (ex.: latência × qualidade); células puladas/falhadas são visualmente distinguíveis; os gráficos são interativos ou exportáveis como imagem. Decisão de escopo desta sessão: o backlog descreve uma US de visualização (gráfico interativo/exportável), que é território de frontend — esta spec cobre só o lado backend: o endpoint de dados que alimenta essa visualização (matriz comparativa + marcação de quais células são Pareto-ótimas). A renderização do gráfico, sua interatividade e a exportação como imagem ficam inteiramente fora de escopo aqui — são responsabilidade do frontend, a partir dos dados deste endpoint."

## Decisão de Projeto (diverge do backlog de propósito)

O backlog original descreve a US-20c como uma funcionalidade de visualização completa (matriz na tela + gráfico interativo/exportável). Nesta sessão, o usuário (time de backend) decidiu escopar esta spec **apenas para o lado de dados**: um endpoint que calcula e expõe a matriz comparativa (métricas-chave por modelo × perfil) e sinaliza quais combinações são Pareto-ótimas — sem gerar, renderizar ou exportar nenhum gráfico. Isso respeita a separação estrita entre backend e frontend já estabelecida no projeto (Princípio V da constituição): a interatividade e a exportação como imagem, citadas no backlog, são responsabilidade exclusiva do frontend a partir dos dados retornados aqui.

## Clarifications

### Session 2026-08-21

- Q: quando algumas células de um benchmark já têm nota de qualidade avaliada e outras não (avaliação parcial via US-22), como o cálculo do Pareto deve tratar isso? → A: só células com qualidade avaliada entram no cálculo de Pareto (3 eixos); células sem qualidade continuam aparecendo na matriz, mas ficam fora dessa comparação — confirma a regra já proposta em FR-005/FR-006, evitando comparar células em critérios desiguais.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consultar a matriz comparativa de um benchmark (Priority: P1)

Como usuário do framework, depois de um benchmark concluir, quero consultar as métricas-chave (latência, qualidade e recurso) de cada combinação modelo × perfil de hardware lado a lado, para comparar os trade-offs entre as combinações testadas sem precisar cruzar manualmente várias consultas separadas.

**Why this priority**: É o valor central da US — sem a matriz consolidada não há base pra identificar trade-offs nem pra calcular a fronteira de Pareto (US2).

**Independent Test**: Executar um benchmark com pelo menos 2 modelos e 2 perfis de hardware, avaliar sua qualidade (US-22), consultar a matriz comparativa e confirmar que cada combinação modelo × perfil aparece com sua latência (mediana), nota de qualidade média e uso de recurso (RAM pico).

**Acceptance Scenarios**:

1. **Given** um benchmark concluído com execuções bem-sucedidas para 2 modelos em 2 perfis de hardware (4 combinações), **When** o usuário consulta a matriz comparativa, **Then** a resposta traz exatamente 4 células, cada uma com a combinação modelo/perfil e suas métricas de latência, qualidade e recurso agregadas entre todos os prompts e repetições daquela combinação.
2. **Given** um benchmark cujas execuções nunca foram avaliadas por qualidade (US-22 nunca disparada), **When** o usuário consulta a matriz comparativa, **Then** cada célula aparece com latência e recurso normalmente, e a métrica de qualidade marcada como indisponível — não como erro nem como zero.

---

### User Story 2 - Identificar quais combinações são Pareto-ótimas (Priority: P2)

Como usuário, quero que a matriz me diga quais combinações modelo × perfil são "Pareto-ótimas" (nenhuma outra combinação é ao menos tão boa em todos os eixos disponíveis e estritamente melhor em pelo menos um), para identificar os melhores trade-offs sem comparar manualmente todas as combinações entre si.

**Why this priority**: É o critério de aceite central que distingue esta US de um simples relatório de métricas — sem a marcação de Pareto, o usuário teria que fazer essa análise manualmente.

**Independent Test**: Montar um benchmark onde uma combinação é claramente melhor em latência, qualidade e recurso do que outra (dominância total); consultar a matriz e confirmar que a combinação dominada não aparece marcada como Pareto-ótima, e a dominante aparece.

**Acceptance Scenarios**:

1. **Given** duas combinações modelo/perfil onde a combinação A tem latência menor, qualidade maior E uso de recurso menor do que a combinação B (A domina B em todos os eixos), **When** o usuário consulta a matriz, **Then** A aparece marcada como Pareto-ótima e B não aparece.
2. **Given** duas combinações onde uma tem latência menor mas a outra tem qualidade maior (nenhuma domina a outra em todos os eixos), **When** o usuário consulta a matriz, **Then** ambas aparecem marcadas como Pareto-ótimas.
3. **Given** um benchmark onde nenhuma célula tem nota de qualidade disponível (nunca avaliado), **When** o usuário consulta a matriz, **Then** o cálculo de Pareto usa só os eixos latência e recurso (2 eixos) para todas as células com esses dados disponíveis — não retorna erro nem fica vazio.
4. **Given** um benchmark onde algumas células têm nota de qualidade e outras não (avaliação parcial), **When** o usuário consulta a matriz, **Then** só as células com os 3 eixos disponíveis (latência, qualidade, recurso) participam do cálculo de Pareto; as células sem qualidade aparecem na matriz com suas métricas disponíveis, mas fora do cálculo de Pareto.

---

### User Story 3 - Distinguir células sem dados (Priority: P3)

Como usuário, quero que combinações modelo × perfil sem nenhuma execução concluída (todas falharam ou foram puladas) apareçam claramente marcadas como "sem dados" na matriz, para não interpretar a ausência de métricas como um resultado bom nem confundir com uma célula que só não tem qualidade avaliada.

**Why this priority**: Evita uma leitura errada da matriz (silêncio interpretado como sucesso) — importante, mas de impacto menor que ter a matriz (US1) e o Pareto (US2) funcionando primeiro.

**Independent Test**: Montar um benchmark onde todas as execuções de uma combinação modelo/perfil falharam ou tiveram timeout; consultar a matriz e confirmar que essa combinação aparece com status "sem dados", sem métricas de latência/qualidade/recurso, e fora do cálculo de Pareto.

**Acceptance Scenarios**:

1. **Given** uma combinação modelo/perfil onde todas as execuções falharam, tiveram timeout ou foram puladas (zero execuções `COMPLETED`), **When** o usuário consulta a matriz, **Then** essa combinação aparece na resposta com um status explícito de "sem dados", sem valores de latência/qualidade/recurso, e não participa do cálculo de Pareto.

---

### Edge Cases

- Benchmark com uma única combinação modelo × perfil: essa combinação é trivialmente Pareto-ótima (não existe nenhuma outra combinação pra dominá-la).
- Duas combinações com métricas idênticas em todos os eixos disponíveis (empate exato): nenhuma domina a outra — ambas aparecem como Pareto-ótimas.
- Benchmark com combinações onde algumas têm recurso indisponível (ex.: amostragem de `ResourceUsageSample` indisponível na plataforma, US-15b) mas latência/qualidade disponíveis: mesma regra da qualidade parcial — só participam do cálculo de Pareto as células com todos os eixos disponíveis usados naquele cálculo.
- Benchmark ainda em execução (não concluído): a matriz reflete o que já está `COMPLETED` até o momento da consulta, igual ao comportamento já existente de `.../resultados/` (US-20a) — não é um erro consultar um benchmark em andamento.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST expor a matriz comparativa de um benchmark: uma célula por combinação modelo × perfil de hardware presente no benchmark, agregando todos os prompts e repetições daquela combinação (agregação mais ampla do que a "célula" de execução já existente em US-20a, que inclui o prompt).
- **FR-002**: Cada célula da matriz MUST trazer, quando disponíveis: latência (mediana, reaproveitando `AnalyticsService.calculate_statistics`), qualidade (nota média das avaliações mais recentes de qualidade das execuções daquela combinação, US-22) e recurso (RAM pico agregada, reaproveitando `AnalyticsService.aggregate_resource_usage`, US-15/US-21).
- **FR-003**: Quando a nota de qualidade não está disponível para uma célula (nenhuma execução daquela combinação foi avaliada), o sistema MUST marcar essa métrica como indisponível para a célula, sem tratar como erro nem como zero.
- **FR-004**: O sistema MUST sinalizar, para cada célula, se ela é Pareto-ótima: nenhuma outra célula participante do cálculo é ao menos tão boa em todos os eixos usados no cálculo e estritamente melhor em pelo menos um (latência menor é melhor, qualidade maior é melhor, recurso menor é melhor).
- **FR-005**: Quando nenhuma célula do benchmark tem qualidade disponível, o cálculo de Pareto MUST usar somente os eixos de latência e recurso (2 eixos), para todas as células que tiverem esses 2 dados disponíveis.
- **FR-006**: Quando pelo menos uma célula do benchmark tem qualidade disponível, o cálculo de Pareto MUST usar os 3 eixos (latência, qualidade, recurso), e só as células com os 3 eixos disponíveis MUST participar desse cálculo — células sem qualidade continuam aparecendo na matriz com suas métricas disponíveis, mas fora do cálculo de Pareto (confirmado em `/speckit-clarify`: nunca cair pra 2 eixos só porque uma célula específica está sem avaliação).
- **FR-007**: Combinações modelo × perfil sem nenhuma execução `COMPLETED` MUST aparecer na matriz com um status explícito de "sem dados", sem valores de latência/qualidade/recurso, e MUST ser excluídas do cálculo de Pareto.
- **FR-008**: Empates (células com métricas idênticas em todos os eixos usados no cálculo) MUST resultar em ambas as células marcadas como Pareto-ótimas (dominância estrita, não dominância fraca).
- **FR-009**: Este endpoint MUST expor apenas dados estruturados — MUST NOT gerar, renderizar ou exportar nenhum gráfico ou imagem (fora de escopo, responsabilidade do frontend).

### Key Entities

- **Célula da matriz comparativa**: agrupamento por combinação modelo × perfil de hardware dentro de um benchmark, agregando todos os prompts e repetições dessa combinação — conceito novo desta US, mais amplo do que a "célula" de execução (modelo × perfil × prompt) já usada em US-20a. Não é uma entidade persistida, é computada sob demanda a partir das `Execution` do benchmark.
- **Fronteira de Pareto**: subconjunto das células da matriz que não são dominadas por nenhuma outra célula participante do mesmo cálculo, nos eixos disponíveis (latência, qualidade, recurso). Não é persistida — computada sob demanda junto da matriz.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para um benchmark com N combinações modelo × perfil, a matriz retorna as N células numa única consulta, cada uma com suas métricas disponíveis.
- **SC-002**: Para um conjunto de células com métricas conhecidas e uma relação de dominância clara e verificável manualmente, o subconjunto marcado como Pareto-ótimo pelo sistema corresponde exatamente ao subconjunto correto matematicamente.
- **SC-003**: Um benchmark nunca avaliado por qualidade (US-22) ainda assim retorna uma matriz e uma fronteira de Pareto válidas (2 eixos), sem erro.
- **SC-004**: Combinações modelo × perfil sem nenhuma execução concluída nunca são omitidas silenciosamente da resposta — sempre aparecem com status "sem dados" explícito.

## Assumptions

- A matriz é calculada para UM benchmark por vez (mesmo escopo de `.../resultados/`, US-20a) — comparar a matriz de dois benchmarks distintos não é objetivo desta US (isso já é papel da US-21, comparação entre benchmarks).
- A métrica de "recurso" usada no eixo do Pareto é RAM pico (`peak_ram_mb`, já calculada por `AnalyticsService.aggregate_resource_usage`) — é a métrica de footprint mais direta já disponível; outras métricas de recurso (CPU%, clock, temperatura) continuam disponíveis na célula como informação complementar, mas não entram no cálculo de Pareto nesta versão.
- A nota de qualidade de uma célula é a média das avaliações mais recentes (`ResponseEvaluation` mais recente por execução, mesmo critério de "avaliação corrente" já usado em US-22) das execuções `COMPLETED` daquela combinação que já foram avaliadas.
- Não há endpoint novo de exportação de imagem, gráfico ou visualização interativa nesta spec — só dados estruturados via API REST, consumidos livremente pelo frontend.
- Esta US não introduz nenhuma entidade de banco de dados nova — tudo é computado sob demanda a partir de `Execution`, `ResponseEvaluation` e `ResourceUsageSample` já existentes.
