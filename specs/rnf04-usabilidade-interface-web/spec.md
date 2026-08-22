# Feature Specification: Usabilidade da Interface Web — Resultados, Avaliação e Comparação de Benchmarks (RNF-04)

**Feature Branch**: `feature-RNF-04-Usabilidade-da-interface-web`

**Created**: 2026-08-21

**Status**: Draft

**Input**: User description: "RNF-04 — Usabilidade da Interface Web. Fechar as telas de frontend que ainda faltam para os fluxos de análise de resultados já prontos no backend (US-20c matriz comparativa/Pareto por benchmark, US-21 comparar dois benchmarks distintos, US-22/US-22a avaliação de qualidade via LLM-as-judge), reorganizando a tela de Resultados hoje monolítica em: (1) lista dos benchmarks finalizados, (2) detalhe/análise de um benchmark específico — com a matriz comparativa modelo×perfil daquele benchmark e a ação de disparar avaliação de qualidade, e (3) uma tela nova de Comparação entre exatamente dois benchmarks distintos. Além disso, expor via API os dados reais de consumo de hardware e latência já coletados no backend (RAM pico, CPU% médio, clock, temperatura, TTFT, tokens/s — hoje presos nos modelos internos de métricas sem nenhuma rota HTTP), substituindo o uso indevido que o frontend faz hoje de campos que não representam essas métricas (um proxy de qualidade sendo lido como se fosse consumo de RAM, e o tempo total de resposta sendo exibido como se fosse TTFT). Toda tela/componente novo deve usar os mesmos componentes de interface já padronizados no restante do sistema."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ver resultados reais de um benchmark finalizado (Priority: P1)

Como pesquisador, acesso uma lista dos benchmarks já finalizados, seleciono um deles e vejo os resultados completos: as respostas geradas, as métricas de desempenho realmente coletadas durante a execução (tempo até o primeiro token, throughput, RAM de pico, CPU% médio, clock e temperatura da CPU quando disponíveis) por modelo e perfil de hardware, e a matriz que cruza modelo × perfil daquele benchmark indicando quais combinações são as mais eficientes (Pareto-ótimas).

**Why this priority**: É o alicerce de todo o resto — sem uma tela de resultados confiável, com dados reais, não há onde pendurar nem a avaliação de qualidade nem a comparação entre benchmarks. Hoje essa tela existe, mas mostra números que não correspondem aos dados reais coletados.

**Independent Test**: Com um benchmark já concluído no sistema (execuções com métricas de hardware persistidas), abrir a lista de resultados, clicar nele, e conferir que os números exibidos (TTFT, throughput, RAM, CPU, matriz modelo×perfil) batem com os dados persistidos no backend — não mais um placeholder ou proxy incorreto.

**Acceptance Scenarios**:

1. **Given** existem benchmarks finalizados no sistema, **When** o pesquisador abre a tela de resultados, **Then** vê uma lista desses benchmarks (nome, data, status) e nenhum benchmark ainda em execução aparece nela.
2. **Given** um benchmark finalizado com execuções que tiveram RAM/CPU amostrados com sucesso, **When** o pesquisador abre os resultados desse benchmark, **Then** os valores de RAM pico e CPU% exibidos são os valores reais coletados durante aquela execução, não um placeholder.
3. **Given** uma execução em que a amostragem de recursos não foi possível, **When** o pesquisador vê os resultados dessa execução, **Then** o sistema indica claramente que o dado está indisponível, em vez de mostrar zero ou um valor enganoso.
4. **Given** um benchmark finalizado com dois ou mais modelos/perfis testados, **When** o pesquisador vê a matriz comparativa daquele benchmark, **Then** as combinações modelo×perfil Pareto-ótimas estão sinalizadas.

---

### User Story 2 - Avaliar a qualidade das respostas de um benchmark (Priority: P2)

Como pesquisador, a partir da tela de resultados de um benchmark já finalizado, disparo uma avaliação de qualidade das respostas geradas (julgamento por IA) e vejo a nota e a justificativa de cada resposta, sem precisar reavaliar o que já foi avaliado antes a menos que eu peça explicitamente.

**Why this priority**: Depende da tela de resultados existir (US1), mas é a segunda peça mais valiosa — sem ela, a avaliação de qualidade já pronta no backend continua invisível e só acessível chamando a API manualmente.

**Independent Test**: Abrir um benchmark concluído sem nenhuma avaliação prévia, clicar em "Avaliar Qualidade", e ver as notas aparecerem por resposta. Reabrir a mesma tela depois e confirmar que as notas persistem sem disparar nova avaliação, a menos que o pesquisador peça reavaliação explicitamente.

**Acceptance Scenarios**:

1. **Given** um benchmark finalizado sem avaliações de qualidade ainda, **When** o pesquisador clica em "Avaliar Qualidade", **Then** o sistema avalia as respostas e passa a exibir nota + justificativa por execução.
2. **Given** um benchmark cujas respostas já foram avaliadas antes, **When** o pesquisador clica em "Avaliar Qualidade" novamente sem marcar reavaliação, **Then** apenas execuções ainda não avaliadas são processadas — as já avaliadas mantêm a nota anterior.
3. **Given** o serviço de avaliação de qualidade não está configurado no backend, **When** o pesquisador tenta avaliar, **Then** vê uma mensagem de erro clara explicando o motivo, sem a tela travar ou falhar silenciosamente.

---

### User Story 3 - Comparar dois benchmarks distintos (Priority: P3)

Como pesquisador, escolho exatamente dois benchmarks finalizados e vejo, numa tela dedicada, uma comparação lado a lado entre eles — desempenho, qualidade e consumo de recursos — para decidir qual configuração (modelo, perfil de hardware, ou ambos) performou melhor.

**Why this priority**: É o cenário de análise mais avançado — mais valioso depois que já existe uma base sólida de resultados por benchmark (US1) e de avaliação de qualidade (US2), que alimentam essa comparação.

**Independent Test**: Com dois benchmarks finalizados no sistema, abrir a tela de comparação, selecionar os dois, e ver as métricas equivalentes de ambos lado a lado, com as diferenças relevantes destacadas.

**Acceptance Scenarios**:

1. **Given** dois benchmarks finalizados existem no sistema, **When** o pesquisador os seleciona na tela de comparação, **Then** vê as métricas de desempenho, qualidade e consumo de recursos dos dois lado a lado.
2. **Given** o pesquisador tenta comparar um benchmark consigo mesmo ou um benchmark ainda sem execuções concluídas, **When** confirma a comparação, **Then** o sistema recusa com uma mensagem explicando o motivo, em vez de mostrar uma comparação vazia ou incorreta.
3. **Given** a tela de comparação está disponível, **When** o pesquisador navega pela interface principal do sistema, **Then** encontra um acesso direto a ela, sem precisar passar por outra tela primeiro.

---

### Edge Cases

- O que a lista de resultados mostra quando nenhum benchmark ainda foi finalizado?
- Como o sistema trata um benchmark finalizado em que todas as execuções falharam (nenhuma resposta gerada com sucesso)?
- Como a matriz comparativa de um benchmark lida com uma combinação modelo×perfil que não teve nenhuma execução concluída?
- O que acontece se o pesquisador pedir avaliação de qualidade de um benchmark sem nenhuma execução concluída (nada a avaliar)?
- Como a tela de comparação lida com dois benchmarks que não têm nenhum modelo ou perfil de hardware em comum?
- Como a interface indica que uma avaliação de qualidade está em andamento (pode levar tempo, já que depende de um serviço externo por resposta)?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST exibir uma lista dos benchmarks já finalizados, com nome, data e status.
- **FR-002**: Usuários MUST poder abrir os resultados completos de um benchmark finalizado a partir dessa lista.
- **FR-003**: A tela de resultados de um benchmark MUST exibir, por modelo e perfil de hardware, as métricas de desempenho realmente coletadas durante a execução: tempo até o primeiro token, throughput, RAM de pico, CPU% médio, e clock/temperatura da CPU quando disponíveis.
- **FR-004**: Quando uma métrica de hardware não pôde ser coletada durante a execução, o sistema MUST indicar isso claramente, em vez de exibir um valor zerado ou enganoso.
- **FR-005**: A tela de resultados de um benchmark MUST exibir uma matriz cruzando modelo × perfil de hardware testados naquele benchmark, com as métricas de latência, qualidade e consumo de recursos de cada combinação, e indicar quais combinações são Pareto-ótimas.
- **FR-006**: Usuários MUST poder disparar, a partir da tela de resultados de um benchmark, uma avaliação de qualidade das respostas geradas naquele benchmark.
- **FR-007**: Por padrão, disparar uma avaliação de qualidade MUST avaliar apenas execuções ainda não avaliadas; usuários MUST ter uma opção explícita para forçar reavaliação de execuções já avaliadas.
- **FR-008**: A tela de resultados MUST exibir a nota e a justificativa da avaliação de qualidade mais recente de cada resposta, quando existir.
- **FR-009**: Se a avaliação de qualidade não puder ser realizada, o sistema MUST comunicar isso ao usuário com uma mensagem clara, sem falhar silenciosamente.
- **FR-010**: Usuários MUST poder escolher exatamente dois benchmarks finalizados distintos e ver uma comparação dedicada entre eles.
- **FR-011**: A tela de comparação MUST reunir as métricas equivalentes dos dois benchmarks lado a lado, destacando as diferenças relevantes de desempenho, qualidade e consumo de recursos.
- **FR-012**: A navegação principal do sistema MUST oferecer acesso direto à tela de comparação entre benchmarks.
- **FR-013**: Um benchmark ainda em execução (não finalizado) MUST continuar acessível pela tela de acompanhamento de execução já existente, não pela lista de resultados.
- **FR-014**: Toda interface nova desta funcionalidade MUST seguir o mesmo padrão visual (componentes reaproveitados) já usado no restante do sistema.

### Key Entities

- **Benchmark Finalizado**: um benchmark cuja execução terminou (todas as células processadas, mesmo que alguma tenha falhado individualmente); é a unidade que a lista de resultados exibe e que a tela de detalhe aprofunda.
- **Métrica de Desempenho por Execução**: tempo até o primeiro token, throughput e tokens gerados, já coletados durante cada execução.
- **Amostra de Consumo de Hardware**: RAM de pico, CPU% médio, clock e temperatura observados durante uma execução; hoje coletada mas não acessível pela interface.
- **Avaliação de Qualidade**: nota e justificativa atribuídas a uma resposta gerada por um avaliador externo (LLM-as-judge), com histórico — cada nova avaliação de uma mesma resposta soma ao histórico, não substitui a anterior.
- **Matriz Comparativa**: agregação que cruza modelo × perfil de hardware dentro de um único benchmark, com a sinalização de quais combinações são Pareto-ótimas.
- **Comparação entre Benchmarks**: contraste lado a lado de métricas equivalentes entre exatamente dois benchmarks finalizados distintos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um pesquisador consegue localizar e abrir os resultados de um benchmark finalizado em até 3 cliques a partir da tela inicial do sistema.
- **SC-002**: 100% das métricas de hardware exibidas na tela de resultados refletem dados reais coletados durante a execução — nenhum valor placeholder ou proveniente de um dado não relacionado.
- **SC-003**: Um pesquisador identifica a combinação modelo×perfil mais eficiente (Pareto-ótima) de um benchmark sem precisar calcular manualmente.
- **SC-004**: Um pesquisador dispara e visualiza a avaliação de qualidade de um benchmark concluído sem sair da tela de resultados.
- **SC-005**: Reabrir uma avaliação de qualidade já realizada não gera nova chamada ao serviço externo de avaliação, a menos que o pesquisador peça explicitamente para reavaliar.
- **SC-006**: Um pesquisador compara dois benchmarks distintos e identifica as diferenças de desempenho, qualidade e consumo de recursos entre eles numa única tela, sem precisar cruzar dados manualmente.

## Assumptions

- O backend já implementa (ou passa a implementar, como parte desta mesma frente de trabalho) os mecanismos necessários para avaliação de qualidade, matriz comparativa por benchmark e comparação entre dois benchmarks — os fluxos de negócio já existem; o que falta é a interface e, no caso das métricas de hardware, a exposição desses dados já coletados por uma via acessível à interface.
- "Benchmark finalizado" significa que a execução terminou (todas as células processadas), independentemente de execuções individuais terem falhado.
- O padrão visual já estabelecido no restante da interface é reaproveitado nas telas novas, não recriado do zero.
- A avaliação de qualidade depende de uma credencial de serviço externo já configurada na infraestrutura do backend; esta funcionalidade não inclui uma tela para configurar essa credencial.
- A comparação entre benchmarks (US Story 3) é sempre entre exatamente dois benchmarks por vez, não um número arbitrário.
