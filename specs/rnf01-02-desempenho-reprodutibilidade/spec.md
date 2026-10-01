# Feature Specification: Desempenho do Orquestrador e Reprodutibilidade dos Resultados (RNF-01 e RNF-02)

**Feature Branch**: `feature-RNF_01_02`

**Created**: 2026-09-08

**Status**: Draft

**Input**: User description: "vamos fazer a RNF 01 e 02" — RNF-01 (Desempenho do orquestrador): o overhead do harness de benchmark deve ser desprezível, medido e documentado, para não contaminar as métricas de inferência dos modelos. RNF-02 (Reprodutibilidade dos resultados): mesma configuração + seed + versões de modelo/Ollama/Docker deve produzir resultados estatisticamente equivalentes, e essas versões devem ficar registradas em cada benchmark.

## Clarifications

### Session 2026-09-08

- Q: Quando o sistema mede o overhead do orquestrador (RNF-01), essa medição deve ser feita por célula individual (modelo×perfil×prompt×repetição) ou agregada para o benchmark inteiro? → A: Por célula individual — cada execução tem sua própria amostra de overhead, comparável ao orçamento do perfil daquela célula específica.
- Q: Para o veredito de reprodutibilidade da US3 ("os resultados são estatisticamente equivalentes?"), qual critério estatístico deve decidir isso? → A: Reutilizar o mesmo teste não-paramétrico já adotado em US-20b (Mann-Whitney U); "equivalente" significa diferença não estatisticamente significativa pelo mesmo critério de significância já usado ali.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Confiar que o overhead do orquestrador não distorce as métricas (Priority: P1)

Como pesquisador, ao consultar os resultados de um benchmark, quero ver quanto de CPU/memória o próprio orquestrador consumiu durante a execução (fora do container do modelo), para ter certeza de que os números de latência, throughput e consumo de recursos que estou comparando entre modelos refletem o modelo — não o custo da ferramenta que o mediu.

**Why this priority**: É a garantia de base de que toda métrica já coletada nas features anteriores (US-14, US-15) é cientificamente válida. Sem isso, qualquer comparação entre modelos pode estar sendo distorcida por um orquestrador pesado, e ninguém tem como saber.

**Independent Test**: Rodar um benchmark qualquer já configurado e, ao final, verificar que o relatório/resultado inclui o consumo de CPU/memória do processo orquestrador durante a execução, separado do consumo do container do modelo, com um valor ou percentual que permita julgar se é desprezível.

**Acceptance Scenarios**:

1. **Given** uma célula (modelo×perfil×prompt×repetição) em execução, **When** essa célula termina, **Then** o sistema registra o consumo de CPU e memória do próprio processo orquestrador durante aquela célula, separado das amostras de consumo do container do modelo.
2. **Given** um benchmark finalizado com overhead do orquestrador registrado por célula, **When** o pesquisador consulta os resultados, **Then** consegue ver esse overhead expresso de forma comparável ao orçamento de recursos do perfil de hardware daquela célula (ex.: percentual do limite de CPU/RAM do perfil usado nela) — mesmo quando o benchmark combina múltiplos perfis.
3. **Given** o overhead do orquestrador em uma célula ultrapassa um limite considerado aceitável, **When** o pesquisador consulta os resultados dessa célula, **Then** o sistema sinaliza isso explicitamente, alertando que as métricas daquela célula podem estar contaminadas.

---

### User Story 2 - Saber exatamente o que rodou em cada benchmark (Priority: P1)

Como pesquisador, quero que cada benchmark registre automaticamente as versões exatas do Docker, do runtime Ollama e de cada modelo usado, junto com a configuração (parâmetros de geração, seed) já salva, para poder afirmar com confiança o que foi testado e permitir que outra pessoa reproduza o mesmo experimento depois.

**Why this priority**: É pré-requisito para a User Story 3 — não dá para validar reprodutibilidade sem primeiro saber, de forma confiável, o que rodou em cada execução passada. Também tem valor imediato: sustenta qualquer resultado já publicado ou comparado (US-20b, US-21) com proveniência auditável.

**Independent Test**: Rodar um benchmark e, ao consultar sua configuração/resultado salvo, verificar que as versões do Docker, do Ollama e de cada modelo usado aparecem registradas, sem precisar consultar o host manualmente.

**Acceptance Scenarios**:

1. **Given** um benchmark é iniciado, **When** a execução começa, **Then** o sistema captura e persiste a versão do Docker, a versão do Ollama e a tag/versão exata de cada modelo envolvido, associadas àquele benchmark.
2. **Given** um benchmark já finalizado, **When** o pesquisador consulta seus dados (tela ou exportação), **Then** essas versões aparecem junto dos demais metadados da configuração (perfis, prompts, parâmetros, seed).
3. **Given** o sistema não conseguiu determinar alguma dessas versões (ex.: comando de versão falhou), **When** o benchmark é registrado, **Then** isso é sinalizado claramente como "não determinado", em vez de omitir o campo ou preencher com um valor enganoso.

---

### User Story 3 - Verificar se repetir um benchmark reproduz os mesmos resultados (Priority: P2)

Como pesquisador, quero reexecutar um benchmark a partir de uma configuração salva (mesmos modelos, perfis, prompts, parâmetros e seed) — gerando uma nova rodada do mesmo benchmark — e saber se os novos resultados são estatisticamente equivalentes aos da rodada anterior, para confirmar que o framework produz medições confiáveis e não resultados que mudam de forma injustificada entre rodadas.

**Why this priority**: Depende das User Stories 1 e 2 estarem em vigor (overhead sob controle e versões registradas) para que uma divergência encontrada aqui seja atribuível a variação real, e não a ruído do próprio harness ou a um ambiente diferente sem registro. É o fechamento da promessa de reprodutibilidade, mas de valor incremental sobre as duas primeiras.

**Independent Test**: Pegar um benchmark já executado, reexecutá-lo nas mesmas condições de hardware (gerando uma nova rodada), e verificar que o sistema apresenta uma comparação entre a rodada original e a nova, indicando se as métricas de latência são estatisticamente equivalentes ou se houve divergência relevante.

**Acceptance Scenarios**:

1. **Given** duas rodadas de execução do mesmo benchmark (mesma configuração-base: modelos+versões, perfis, prompts, parâmetros e seed efetivamente usados em cada uma), **When** o pesquisador pede para compará-las quanto à reprodutibilidade, **Then** o sistema indica se as métricas de latência são estatisticamente equivalentes entre as duas rodadas.
2. **Given** duas rodadas comparadas quanto à reprodutibilidade divergem em alguma versão de ambiente registrada (ex.: versão do Ollama diferente), **When** o pesquisador vê o resultado da comparação, **Then** o sistema sinaliza essa divergência de ambiente como possível explicação, em vez de apresentar a comparação como se as condições fossem idênticas.
3. **Given** um benchmark salvo, **When** o pesquisador escolhe reexecutá-lo, **Then** o sistema usa a mesma configuração (modelos+versões, perfis, prompts, parâmetros, seed) sem exigir que o usuário a informe novamente, criando uma nova rodada do mesmo benchmark.
4. **Given** o benchmark foi editado (ex.: seed, prompts ou parâmetros de geração alterados) entre duas rodadas, **When** o pesquisador pede a verificação de reprodutibilidade entre essas rodadas, **Then** o sistema detecta a divergência de configuração-base e recusa a comparação (FR-013), em vez de comparar como se as rodadas fossem idênticas.

---

### Edge Cases

- O que acontece se o processo orquestrador e o container do modelo competirem pelo mesmo núcleo de CPU no host, inflando o overhead medido sem que o orquestrador tenha ficado mais pesado?
- Como o sistema trata a medição de overhead quando o benchmark é interrompido no meio (falha ou cancelamento) antes de terminar?
- O que acontece quando a versão do Docker ou do Ollama muda no meio de uma sequência de execuções de um mesmo benchmark (ex.: atualização do host entre células)?
- Como a verificação de reprodutibilidade (US3) se comporta quando as duas rodadas usam a mesma configuração, mas o host tinha folga de recursos diferente no momento de cada uma (ex.: outro processo pesado rodando)?
- O que acontece se o pesquisador tentar verificar reprodutibilidade entre duas rodadas que não compartilham a mesma configuração-base — seja porque partiram de benchmarks diferentes, seja porque o mesmo benchmark foi editado (modelos, perfis, prompts, parâmetros de geração ou seed) entre uma rodada e outra?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST medir o consumo de CPU e memória do próprio processo orquestrador durante cada célula de execução (combinação modelo×perfil×prompt×repetição), de forma separada do consumo do container do modelo sob teste.
- **FR-002**: O sistema MUST persistir essa medição de overhead do orquestrador associada à célula que a originou e disponibilizá-la para consulta junto dos demais resultados daquela célula.
- **FR-003**: O sistema MUST expressar o overhead do orquestrador de forma comparável ao orçamento de recursos do perfil de hardware daquela célula específica (ex.: percentual do limite de CPU/RAM configurado no perfil usado naquela célula), para que o pesquisador julgue se é desprezível — inclusive quando o benchmark combina múltiplos perfis.
- **FR-004**: O sistema MUST sinalizar de forma explícita quando o overhead do orquestrador em uma célula ultrapassar um limiar configurável considerado aceitável, alertando sobre possível contaminação das métricas daquela célula.
- **FR-005**: O sistema MUST capturar e registrar, no início de cada benchmark, a versão do Docker e a versão do runtime Ollama em uso no host, além da tag/versão exata de cada modelo já capturada hoje.
- **FR-006**: Essas versões de ambiente MUST ser imutáveis após o início do benchmark (snapshot da execução), mesmo que o host seja atualizado depois.
- **FR-007**: As versões de ambiente registradas MUST estar disponíveis junto dos demais metadados de configuração do benchmark (perfis, modelos, prompts, parâmetros, seed) tanto na consulta quanto nas exportações (CSV/JSON) já existentes.
- **FR-008**: Quando o sistema não conseguir determinar a versão do Docker ou do Ollama no momento do registro, MUST marcar esse campo como indeterminado de forma explícita, em vez de omiti-lo ou preencher com um valor padrão enganoso.
- **FR-009**: Usuários MUST poder selecionar duas rodadas de execução do mesmo benchmark que compartilhem a mesma configuração-base (modelos+versões, perfis, prompts, parâmetros de geração, seed) e solicitar uma verificação de reprodutibilidade entre elas.
- **FR-010**: A verificação de reprodutibilidade MUST indicar, usando o mesmo teste estatístico não-paramétrico já adotado para comparação de latência (Mann-Whitney U, método de US-20b) e o mesmo critério de significância, se as métricas de latência das duas rodadas são estatisticamente equivalentes — "equivalente" significa que o teste não encontrou diferença estatisticamente significativa entre as duas amostras.
- **FR-011**: Quando as versões de ambiente (Docker/Ollama) registradas nas duas rodadas comparadas divergirem, o sistema MUST sinalizar essa divergência como possível fator explicativo de qualquer diferença encontrada, sem que isso por si só bloqueie a comparação (distinto de FR-013, que trata de divergência na configuração-base do experimento, não do ambiente de execução).
- **FR-012**: O sistema MUST permitir reexecutar um benchmark salvo — criando uma nova rodada — sem exigir que o usuário informe novamente modelos, perfis, prompts, parâmetros ou seed.
- **FR-013**: O sistema MUST verificar, antes de calcular qualquer equivalência estatística, se as duas rodadas solicitadas para a verificação de reprodutibilidade compartilham a mesma configuração-base — mesmos modelos+versões, perfis, prompts, parâmetros de geração e seed efetivamente usados em cada rodada, não apenas se as duas pertencem ao mesmo benchmark (um benchmark pode ser editado entre rodadas, ver Assumptions). Quando divergirem, o sistema MUST recusar a operação com uma mensagem explicando quais aspectos da configuração-base divergiram.

### Key Entities

- **Amostra de Overhead do Orquestrador**: consumo de CPU e memória do processo orquestrador durante uma célula de execução (modelo×perfil×prompt×repetição), comparável ao orçamento do perfil daquela célula específica; distinto da amostra de consumo de recursos do container do modelo (já coletada em US-15). Pode ser agregada por benchmark para fins de relatório, mas a granularidade de captura é sempre por célula.
- **Metadados de Ambiente de Execução**: versão do Docker, versão do runtime Ollama e tag/versão exata de cada modelo, capturados como snapshot por rodada de execução (não apenas uma vez por benchmark, já que um benchmark pode ser reexecutado em rodadas com ambiente diferente).
- **Configuração-Base de uma Rodada**: modelos+versões, perfis de hardware, prompts e parâmetros de geração (incluindo seed) efetivamente usados numa rodada específica de um benchmark — capturada por rodada para permitir comparar duas rodadas do mesmo benchmark mesmo que o benchmark tenha sido editado entre uma rodada e outra.
- **Verificação de Reprodutibilidade**: comparação entre duas rodadas de execução do mesmo benchmark. Primeiro valida se as duas compartilham a mesma configuração-base (recusando com mensagem clara se não — FR-013); se compartilharem, produz um veredito de equivalência estatística das métricas de latência e sinaliza eventuais divergências de ambiente (Docker/Ollama) entre elas (FR-011).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para qualquer benchmark finalizado, um pesquisador consegue ver o overhead de CPU/memória do orquestrador sem precisar instrumentar nada manualmente.
- **SC-002**: Em condições normais de uso (host sem outros processos pesados concorrentes), o overhead do orquestrador medido em cada célula fica abaixo de 5% do orçamento de CPU/RAM do perfil de hardware usado naquela célula.
- **SC-003**: 100% dos benchmarks executados após esta feature têm as versões de Docker, Ollama e modelo(s) registradas e consultáveis, sem exigir consulta manual ao host.
- **SC-004**: Um pesquisador reexecuta uma configuração salva e obtém um veredito de reprodutibilidade (equivalente ou divergente) sem precisar montar a comparação manualmente a partir dos dados crus.
- **SC-005**: Quando duas rodadas comparadas por reprodutibilidade divergem em alguma versão de ambiente, 100% dessas divergências são sinalizadas ao pesquisador junto do resultado da comparação.
- **SC-006**: 100% das tentativas de verificar reprodutibilidade entre duas rodadas com configuração-base diferente (modelos, perfis, prompts, parâmetros de geração ou seed) são recusadas com uma mensagem explicando o motivo, em vez de produzir um veredito de equivalência enganoso.

## Assumptions

- "Overhead do orquestrador" refere-se ao processo que orquestra a execução do benchmark (fora do container Docker do modelo sob teste), não ao overhead do próprio Docker/cgroup em si — esse último já é inerente à simulação de hardware (US-11) e não é o alvo desta feature.
- O limiar considerado "aceitável" para o overhead do orquestrador (FR-004) é configurável pelo time, com um valor-padrão inicial de 5% do orçamento de CPU/RAM do perfil daquela célula, alinhado ao SC-002; pode ser ajustado com base em medições reais do primeiro uso.
- A captura de versões de Docker e Ollama é feita consultando o próprio host/daemon no início do benchmark (ex.: comando/API de versão já expostos por essas ferramentas), sem exigir configuração manual do usuário.
- A verificação de reprodutibilidade (User Story 3) reutiliza a mesma base estatística já definida para comparação de latência entre modelos (US-20b: teste não-paramétrico, tamanho de efeito), aplicada agora entre duas rodadas da mesma configuração-base em vez de entre modelos distintos.
- "Mesma configuração base" para fins de reprodutibilidade significa: mesmos modelos e versões, mesmo(s) perfil(is) de hardware, mesmos prompts, mesmos parâmetros de geração e mesma seed — já suficiente para reexecução determinística segundo a definição de RNF-02 no backlog.
- Como um benchmark pode ser editado (modelos, perfis, prompts, parâmetros de geração, seed) entre duas rodadas de execução — nada nesta ou em features anteriores impede essa edição —, a checagem de "mesma configuração-base" (FR-009/FR-013) compara o que foi efetivamente usado em cada rodada, não apenas se as duas rodadas pertencem ao mesmo benchmark. Isso exige que modelos, perfis, prompts, parâmetros de geração e seed sejam capturados por rodada (não só uma vez por benchmark), da mesma forma que as versões de Docker/Ollama já são (FR-005/FR-006).
- Divergências de reprodutibilidade causadas por variação de carga do host (outros processos concorrentes) fora do controle do orquestrador estão fora do escopo de correção desta feature; o sistema apenas relata a divergência quando ela ocorre, sem eliminá-la, conforme já observado em US-11b (execução sequencial e isolada).
- O veredito de "equivalente" na verificação de reprodutibilidade (FR-010) é baseado em ausência de diferença estatisticamente significativa (mesmo teste e critério de significância de US-20b), não em um teste de equivalência dedicado (ex.: TOST). Isso é uma limitação estatística conhecida e aceita conscientemente para reaproveitar a infraestrutura já existente — "não encontrou diferença" é tratado como proxy aceitável de "equivalente" para os fins deste framework, não como prova formal de equivalência.
