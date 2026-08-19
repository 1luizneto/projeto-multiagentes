# Feature Specification: Comparar Benchmarks Distintos

**Feature Branch**: `021-comparar-benchmarks-distintos`

**Created**: 2026-08-17

**Status**: Draft

**Input**: User description: "US-21 — Comparar benchmarks distintos (EP-05). Como usuário, quero comparar dois benchmarks distintos, para avaliar mudanças entre configurações ou execuções. Critérios de aceitação (Backlog Edge AI PDF, EP-05/US-21): (1) É possível selecionar dois benchmarks salvos e compará-los; (2) As diferenças de métricas são exibidas lado a lado; (3) Diferenças de configuração entre os dois são sinalizadas."

## Clarifications

### Session 2026-08-17

- Q: A comparação lado a lado (FR-005) deve cobrir só métricas de desempenho (latência/throughput/taxa de sucesso, já agregadas hoje), ou também consumo de recursos (RAM/CPU/clock/temperatura, US-15/15b) e qualidade de resposta — mesmo sabendo que nenhuma das duas tem agregação por benchmark pronta hoje, e que qualidade não é a US-22 completa (sem rubrica/LLM-as-judge)? → A: Cobrir tudo — desempenho, consumo de recursos e um indicador simplificado de qualidade —, aceitando que isso exige construir agregação nova por benchmark para recursos e qualidade, com esta última explicitamente como um proxy simplificado (baseado no `analyze_response_quality` já existente), não a US-22 completa.

### Achados do `/speckit-analyze` (2026-08-17, pós-`/speckit-tasks`)

- **A1 (ambiguidade)**: FR-005a/FR-005b diziam "indicar a ausência desse dado" no singular, mas a ausência é por benchmark — um lado pode ter dado de recurso/qualidade e o outro não. Resolvido tornando `available` por lado (`available_a`/`available_b`) explícito no contrato, em vez de um único booleano por bloco (ver FR-005a/FR-005b atualizados, data-model.md e contracts/comparar-benchmarks.md).
- **U1 (subespecificação)**: FR-006 não prevía que `AnalyticsService.calculate_statistics` (US-13b) já zera `latency_seconds`/`throughput_tps` quando um benchmark não tem amostra warm suficiente (`has_sufficient_warm_samples=False`) — sem tratamento, a comparação elegeria um "vencedor" de latência baseado num valor zerado não-representativo. Resolvido com o novo FR-006a.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Comparar métricas de dois benchmarks lado a lado (Priority: P1)

O usuário já executou dois benchmarks salvos (por exemplo, o mesmo conjunto de modelos em dois perfis de hardware diferentes, ou duas versões de configuração do mesmo experimento) e quer entender, de forma direta, como as métricas de um se comparam às do outro — sem precisar abrir os resultados brutos de cada um separadamente e montar a comparação manualmente.

**Why this priority**: É o núcleo do valor da US — sem a comparação de métricas lado a lado, não há "comparar benchmarks", só duas telas de resultado abertas ao mesmo tempo.

**Independent Test**: Selecionar dois benchmarks concluídos (com execuções registradas) e solicitar a comparação; verificar que as métricas agregadas de cada um (latência, throughput, taxa de sucesso) aparecem emparelhadas, identificadas por benchmark de origem.

**Acceptance Scenarios**:

1. **Given** dois benchmarks salvos, ambos com execuções concluídas, **When** o usuário seleciona os dois e pede a comparação, **Then** o sistema retorna as métricas agregadas (latência, throughput, taxa de sucesso) de cada benchmark lado a lado, identificadas por qual benchmark cada valor pertence.
2. **Given** uma comparação entre dois benchmarks, **When** o resultado é exibido, **Then** para cada métrica fica claro qual dos dois benchmarks teve o valor maior/melhor, sem o usuário precisar calcular a diferença manualmente.
3. **Given** dois benchmarks com conjuntos de modelos/perfis diferentes entre si, **When** a comparação é solicitada, **Then** o sistema ainda retorna a comparação no nível agregado do benchmark (não bloqueia a comparação por os dois não terem exatamente a mesma matriz modelo×perfil×prompt).

---

### User Story 2 - Sinalizar diferenças de configuração entre os dois benchmarks (Priority: P1)

Ao comparar dois benchmarks, o usuário precisa saber se uma diferença de métrica reflete uma mudança real de desempenho ou é só efeito de os dois terem sido configurados de forma diferente (modelos distintos, perfil de hardware distinto, número de repetições distinto, parâmetros de geração distintos). Sem isso, a comparação de métricas da User Story 1 pode levar a conclusões erradas.

**Why this priority**: É um critério de aceitação explícito da US e o motivo central por trás dela ("avaliar mudanças entre configurações ou execuções") — sem sinalizar as diferenças de config, a comparação de métricas fica sem contexto para ser interpretada corretamente. Fica no mesmo nível de prioridade da US1 porque as duas juntas formam o mínimo entregável da US-21.

**Independent Test**: Comparar dois benchmarks que diferem em pelo menos um aspecto de configuração (ex.: `number_of_executions` diferente, ou um modelo a mais em um dos dois) e verificar que essa diferença aparece sinalizada explicitamente no resultado da comparação, separada das métricas.

**Acceptance Scenarios**:

1. **Given** dois benchmarks com o mesmo conjunto de modelos e perfis de hardware mas número de repetições (N) diferente, **When** a comparação é solicitada, **Then** essa diferença de configuração é sinalizada explicitamente no resultado.
2. **Given** dois benchmarks com conjuntos de modelos parcialmente diferentes (um modelo presente em só um dos dois), **When** a comparação é solicitada, **Then** o sistema sinaliza quais modelos são exclusivos de cada benchmark e quais são comuns aos dois.
3. **Given** dois benchmarks com parâmetros de geração diferentes (ex.: `temperature` diferente), **When** a comparação é solicitada, **Then** essa diferença é sinalizada, já que ela pode explicar diferenças na qualidade/variância das respostas.
4. **Given** dois benchmarks com exatamente a mesma configuração (mesmos modelos, perfis, prompts, N, parâmetros de geração e timeout), **When** a comparação é solicitada, **Then** o sistema indica explicitamente que não há diferenças de configuração entre eles.

---

### User Story 3 - Impedir comparação com dados insuficientes (Priority: P2)

Nem todo benchmark salvo já tem resultados prontos para comparar (pode ainda não ter sido executado, ou ter sido cancelado antes de gerar nenhuma execução concluída). O usuário precisa de uma mensagem clara nesse caso, em vez de uma comparação vazia ou de um erro genérico.

**Why this priority**: É um caso de borda importante para a usabilidade, mas não bloqueia o valor central da US (comparar dois benchmarks que já têm resultado) — por isso fica em P2, um refinamento sobre as User Stories 1 e 2.

**Independent Test**: Tentar comparar um benchmark com execuções concluídas contra um benchmark sem nenhuma execução concluída (ex.: ainda `PENDING`); verificar que o sistema recusa a comparação com uma mensagem explicando qual dos dois benchmarks não tem dados suficientes.

**Acceptance Scenarios**:

1. **Given** um benchmark sem nenhuma execução concluída, **When** o usuário tenta compará-lo com outro benchmark, **Then** o sistema recusa a comparação e informa claramente qual benchmark não tem resultados suficientes.
2. **Given** um identificador de benchmark que não existe, **When** o usuário tenta usá-lo numa comparação, **Then** o sistema informa claramente que o benchmark não foi encontrado.

---

### User Story 4 - Comparar consumo de recursos e qualidade de resposta (Priority: P2)

Além do desempenho (latência/throughput), o usuário quer saber se um benchmark foi mais "pesado" que o outro (RAM/CPU consumidos, indícios de throttling térmico) e se a qualidade das respostas geradas foi equivalente — dois benchmarks podem ter latência parecida mas um deles consumir muito mais recurso ou gerar respostas piores, o que muda completamente a conclusão sobre qual configuração é melhor.

**Why this priority**: Complementa o valor central da US1 com uma visão mais completa do trade-off entre os dois benchmarks, mas a comparação de desempenho (US1) já entrega valor sozinha — por isso fica em P2, como uma fatia adicional e independentemente entregável.

**Independent Test**: Comparar dois benchmarks cujas execuções têm amostras de consumo de recursos e prompts com ground-truth associado; verificar que RAM pico, CPU% médio e um indicador de qualidade aparecem lado a lado, junto das métricas de desempenho já cobertas pela US1.

**Acceptance Scenarios**:

1. **Given** dois benchmarks cujas execuções têm amostras de consumo de recursos disponíveis, **When** a comparação é solicitada, **Then** o sistema retorna RAM pico e CPU% médio agregados de cada benchmark lado a lado, indicando qual consumiu menos recurso.
2. **Given** um benchmark cujas execuções têm clock/temperatura amostrados (US-15b), **When** a comparação é solicitada, **Then** esses valores agregados também aparecem, junto de qualquer sinalização de throttling suspeito já registrada nas amostras.
3. **Given** dois benchmarks com prompts que têm resposta esperada (ground-truth) associada, **When** a comparação é solicitada, **Then** o sistema retorna um indicador agregado simplificado de qualidade (proxy baseado em correspondência exata/similaridade com a resposta esperada) de cada benchmark lado a lado — deixando explícito que não é uma avaliação completa por rubrica ou LLM-as-judge (essa é a US-22, fora de escopo aqui).
4. **Given** um benchmark cujas execuções não têm nenhuma amostra de consumo de recursos disponível (ex.: `sampling_method=unavailable` em todas), **When** a comparação é solicitada, **Then** o sistema indica explicitamente a ausência desse dado para aquele benchmark, em vez de reportar RAM/CPU como zero.
5. **Given** um benchmark cujos prompts não têm nenhuma resposta esperada (ground-truth) associada, **When** a comparação é solicitada, **Then** o sistema indica explicitamente que não há dado de qualidade disponível para aquele benchmark, em vez de reportar uma nota zerada.

---

### Edge Cases

- O que acontece quando o usuário tenta comparar um benchmark consigo mesmo (mesmo identificador nos dois lados)? O sistema deve recusar com uma mensagem clara, já que não há comparação significativa a fazer.
- Como o sistema trata benchmarks com execuções parcialmente falhas/puladas (nem todas COMPLETED)? As métricas agregadas de cada benchmark já refletem isso individualmente (taxa de sucesso, contagem de falhas) — a comparação deve expor esses agregados, não recalcular do zero.
- Como o sistema trata benchmarks cujo perfil de hardware ou modelo referenciado foi excluído depois da execução? A comparação deve continuar funcionando usando o snapshot de configuração já persistido no benchmark, sem depender do registro atual (vivo) de perfil/modelo.
- O que acontece quando os dois benchmarks empatam numa métrica (ex.: mesma taxa de sucesso)? O sistema sinaliza explicitamente o empate para aquela métrica, em vez de eleger arbitrariamente um dos dois como "melhor".
- O que acontece quando um benchmark comparado não tem amostra warm suficiente (todas as execuções bem-sucedidas foram cold start, ex.: célula com N=1)? `latency_seconds_mean`/`latency_seconds_p95`/`throughput_tps_mean` vêm sem indicação de favorito para esse benchmark (FR-006a), mesmo que `calculate_statistics` retorne `0.0` para esses campos — o `0.0` não é tratado como "mais rápido".
- O que acontece quando os dois benchmarks comparados não têm nenhum modelo ou perfil de hardware em comum (conjuntos totalmente disjuntos)? A comparação de métricas de desempenho (FR-011) continua funcionando normalmente no nível agregado do benchmark; `config_diff.models`/`config_diff.hardware_profiles` mostram `common=[]` e todo o resto em `only_a`/`only_b`.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir que o usuário identifique dois benchmarks salvos distintos para comparação.
- **FR-002**: O sistema MUST recusar a comparação quando os dois identificadores informados forem do mesmo benchmark, com uma mensagem explicando o motivo.
- **FR-003**: O sistema MUST recusar a comparação quando qualquer um dos dois benchmarks não existir, informando qual identificador não foi encontrado.
- **FR-004**: O sistema MUST recusar a comparação quando qualquer um dos dois benchmarks não tiver nenhuma execução concluída, informando qual benchmark não tem dados suficientes.
- **FR-005**: O sistema MUST retornar, para cada benchmark comparado, as métricas de desempenho já agregadas hoje (latência, throughput, taxa de sucesso, tamanho de amostra) organizadas lado a lado por benchmark de origem.
- **FR-005a**: O sistema MUST retornar também, para cada benchmark comparado, um agregado de consumo de recursos (RAM pico, CPU% médio e, quando amostrados, clock e temperatura da CPU e sinalização de throttling) calculado a partir das amostras de recurso das execuções desse benchmark. A disponibilidade desse dado MUST ser sinalizada **por benchmark, independentemente do outro lado** (um benchmark pode ter amostra de recurso disponível enquanto o outro não) — quando um benchmark não tiver nenhuma amostra disponível, o sistema MUST indicar explicitamente a ausência desse dado *para aquele benchmark* em vez de reportar um valor zerado, mesmo que o outro benchmark da comparação tenha o dado completo.
- **FR-005b**: O sistema MUST retornar também, para cada benchmark comparado, um indicador agregado simplificado de qualidade de resposta, calculado sobre as execuções cujo prompt tem resposta esperada (ground-truth) associada. Esse indicador é um proxy simplificado (reaproveitando a avaliação objetiva já existente de correspondência exata/similaridade) — a avaliação completa por rubrica ou LLM-as-judge (US-22) está fora do escopo desta US. A disponibilidade desse dado MUST ser sinalizada **por benchmark, independentemente do outro lado**, seguindo a mesma regra do FR-005a — quando nenhuma execução do benchmark tiver ground-truth associado, o sistema MUST indicar explicitamente a ausência desse dado *para aquele benchmark* em vez de reportar uma nota zerada.
- **FR-005c**: O sistema MUST retornar também, quando disponível, o tamanho em disco dos modelos usados em cada benchmark comparado (US-16).
- **FR-006**: Para toda métrica comparada em que exista uma direção clara de "melhor" (ex.: menor latência, maior throughput, maior taxa de sucesso, menor consumo de RAM/CPU, maior indicador de qualidade) **e ambos os lados tenham dado válido disponível para ela**, o sistema MUST indicar qual dos dois benchmarks teve o valor mais favorável, ou sinalizar explicitamente empate quando os dois valores forem iguais. Quando um dos dois lados não tem dado disponível para aquela métrica (FR-005a/FR-005b) ou não tem amostra suficiente (FR-006a), o sistema MUST omitir a indicação de favorito para essa métrica em vez de eleger um vencedor com base em dado ausente/não-representativo. Métricas sem direção clara de "melhor" (ex.: tamanho em disco) MUST ser exibidas lado a lado sem indicação de favorito.
- **FR-006a**: Quando um benchmark comparado não tiver amostra warm suficiente para as métricas de latência/throughput (`has_sufficient_warm_samples=False`, critério já usado por `AnalyticsService.calculate_statistics`, US-13b), o sistema MUST sinalizar essa insuficiência na comparação e MUST omitir a indicação de favorito (FR-006) para `latency_seconds_mean`, `latency_seconds_p95` e `throughput_tps_mean` — o valor zerado que `calculate_statistics` já retorna nesse caso não representa uma medição real e não pode decidir a comparação. `success_rate` e `sample_size` não são afetados por essa regra.
- **FR-007**: O sistema MUST comparar a configuração dos dois benchmarks nos seguintes aspectos: modelos selecionados, perfis de hardware selecionados, número de repetições (N), parâmetros de geração (temperature, seed, num_predict, num_ctx) e timeout por execução.
- **FR-008**: O sistema MUST sinalizar explicitamente quais aspectos de configuração (dentre os listados em FR-007) diferem entre os dois benchmarks, e quais são idênticos.
- **FR-009**: O sistema MUST indicar quais modelos e quais perfis de hardware são exclusivos de cada benchmark e quais são comuns aos dois, quando os conjuntos selecionados diferirem.
- **FR-010**: O sistema MUST indicar explicitamente quando não houver nenhuma diferença de configuração entre os dois benchmarks comparados.
- **FR-011**: A comparação de métricas (FR-005/FR-006) MUST funcionar mesmo quando os dois benchmarks não compartilharem os mesmos modelos/perfis/prompts — a comparação ocorre no nível agregado do benchmark, não exige matriz idêntica entre os dois.

### Key Entities

- **Benchmark Comparado**: Um dos dois benchmarks salvos selecionados para a comparação — contribui com sua configuração (modelos, perfis, prompts, parâmetros) e suas métricas agregadas já calculadas.
- **Resultado de Comparação**: O par de benchmarks comparados, junto com as métricas de cada um organizadas lado a lado e a lista de diferenças/semelhanças de configuração identificadas entre eles. Não é necessariamente persistido — pode ser calculado sob demanda a cada comparação.
- **Diferença de Configuração**: Um aspecto específico da configuração (ex.: número de repetições, modelo selecionado, parâmetro de geração) em que os dois benchmarks comparados divergem, junto com o valor de cada lado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Um usuário com dois benchmarks já concluídos consegue obter a comparação completa (métricas + diferenças de configuração) em uma única solicitação, sem precisar cruzar dados manualmente entre os dois resultados.
- **SC-002**: 100% das diferenças de configuração listadas em FR-007 (modelos, perfis, N, parâmetros de geração, timeout), quando presentes entre os dois benchmarks, aparecem sinalizadas no resultado da comparação.
- **SC-003**: Ao comparar dois benchmarks com configuração idêntica, o sistema reporta corretamente "nenhuma diferença de configuração" em vez de listar falsas diferenças.
- **SC-004**: Tentativas de comparação inválidas (benchmark inexistente, benchmark sem resultados, comparar um benchmark consigo mesmo) resultam em mensagem de erro específica o suficiente para o usuário entender o que corrigir, em vez de uma falha genérica.
- **SC-005**: Quando disponíveis, as métricas de consumo de recursos e o indicador de qualidade aparecem na mesma comparação das métricas de desempenho, sem o usuário precisar consultar outra tela ou solicitação separada.
- **SC-006**: Quando um benchmark não tem amostra de recurso, nenhum prompt com ground-truth, ou amostra warm suficiente para latência/throughput (FR-006a), a comparação indica explicitamente a ausência/insuficiência do dado para aquele benchmark — nunca um valor zerado que possa ser mal interpretado como "consumiu zero recurso", "qualidade zero" ou "mais rápido", e nunca elegendo um vencedor nessa métrica com base nesse dado.

## Assumptions

- "Benchmark salvo" corresponde a um `BenchmarkConfig` já existente no sistema (não é necessário que esteja com status `COMPLETED`; basta ter ao menos uma execução `COMPLETED` para fornecer métricas — mesmo critério de dados suficientes já usado em `AnalyticsService.calculate_statistics`).
- As métricas de desempenho da FR-005 são as já produzidas pelo mecanismo de agregação existente (US-14/US-17, `AnalyticsService.calculate_statistics`/`generate_results`) — nenhum cálculo novo aqui, só organização e comparação dos agregados já existentes.
- As métricas de consumo de recursos (FR-005a) e o indicador de qualidade (FR-005b) **não têm agregação por benchmark pronta hoje** — só existem em nível de execução individual (`ResourceUsageSample` por execução; `analyze_response_quality` chamado por execução). Esta US introduz a agregação por benchmark desses dois grupos, reaproveitando os dados/funções já existentes em nível de execução, sem recalcular nada do zero (ver Clarifications, 2026-08-17).
- O indicador de qualidade da FR-005b é deliberadamente um proxy simplificado (correspondência exata/similaridade), não a avaliação por rubrica ou LLM-as-judge da US-22 — essa US permanece não implementada e fora de escopo aqui.
- Esta US cobre a capacidade de comparação em si (seleção de dois benchmarks, cálculo da comparação, exposição do resultado); a apresentação visual da comparação na interface web é escopo da US-26 (Dashboard de Resultados) / EP-06, não desta US.
- A comparação é sempre entre exatamente dois benchmarks por vez, conforme o texto da US ("comparar dois benchmarks distintos") — comparação de três ou mais benchmarks simultaneamente está fora do escopo.
- Diferenças de configuração em prompts (texto dos prompts, presença de ground-truth) não entram na lista fixa de FR-007 nesta primeira versão — o foco são os aspectos que afetam diretamente a comparabilidade das métricas (modelos, hardware, N, parâmetros de geração, timeout), que é o que o critério de aceite do backlog enfatiza ("diferenças de configuração... são sinalizadas").
