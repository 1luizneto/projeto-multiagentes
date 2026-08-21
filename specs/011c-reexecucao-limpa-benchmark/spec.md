# Feature Specification: Reexecução Limpa de Benchmark

**Feature Branch**: `011c-reexecucao-limpa-benchmark`

**Created**: 2026-08-21

**Status**: Draft

**Input**: User description: "EP-03 / US-11c — Reexecução limpa de benchmark. Gap descoberto organicamente durante a US-20a (não é uma US oficial do backlog ainda): hoje, quando um usuário reexecuta um benchmark que já rodou (parcial ou totalmente, com execuções COMPLETED/FAILED de tentativas anteriores), BenchmarkExecutor.prepare_executions() só apaga execuções ainda PENDING e recria a matriz inteira (modelos x perfis x prompts x tentativas) do zero — as execuções COMPLETED/FAILED antigas ficam intactas no banco, coexistindo com as novas PENDING de mesmo attempt_number pra mesma célula. Isso duplica execuções por célula e mistura dados de 'gerações' de execução diferentes nas estatísticas agregadas por célula (US-20a) e em qualquer análise que dependa de contagem/agregação por célula (US-20b, US-20c, US-21). Critério de aceite: reexecutar um benchmark já rodado deve limpar/isolar as execuções de tentativas anteriores antes de gerar as novas, garantindo que as estatísticas por célula nunca misturem execuções de 'runs' diferentes."

## Clarifications

### Session 2026-08-21

- Q: Ao reexecutar um benchmark já concluído, os dados da rodada anterior (avaliações de qualidade, amostras de consumo de recurso, respostas geradas) devem ser apagados permanentemente junto com as execuções antigas, ou preservados de alguma forma antes da limpeza? → A: preservados — execuções (e dados associados) de rodadas anteriores nunca são apagadas; passam a ficar marcadas como pertencentes a uma rodada anterior, excluídas das agregações/estatísticas ativas, mas continuam existindo no banco.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Reexecutar um benchmark já concluído sem misturar dados de rodadas diferentes (Priority: P1)

Como usuário do framework, depois que um benchmark já terminou de rodar (todas as células concluídas ou falhadas), quero poder disparar a execução de novo e ter uma rodada nova, sem que as estatísticas por célula (latência, qualidade, consumo de recurso) misturem execuções da rodada antiga com as da rodada nova — mas sem perder o histórico da rodada anterior.

**Why this priority**: É o problema central do gap — hoje, reexecutar um benchmark já concluído duplica execuções por célula e contamina qualquer estatística/comparação que dependa de contagem ou agregação por célula (US-20a, US-20b, US-20c, US-21), tornando os resultados não confiáveis sem que o usuário perceba.

**Independent Test**: Executar um benchmark até a conclusão, reexecutá-lo sem alterar a configuração, e confirmar que (a) o número de execuções da rodada atual por célula bate exatamente com `number_of_executions`, (b) as estatísticas agregadas refletem só a rodada mais recente, e (c) as execuções da rodada anterior continuam existindo no banco, não foram apagadas.

**Acceptance Scenarios**:

1. **Given** um benchmark com todas as células `COMPLETED`, **When** o usuário dispara a execução novamente sem alterar a configuração, **Then** uma nova rodada de execuções é criada, distinguível da anterior, e o número de execuções da rodada atual por célula é igual a `number_of_executions`.
2. **Given** um benchmark com algumas células `COMPLETED` e outras `FAILED` (rodada anterior terminou com falhas parciais), **When** o usuário dispara a execução novamente, **Then** o mesmo comportamento se aplica — uma nova rodada é criada, a rodada anterior (sucessos e falhas) permanece intacta no banco, apenas fora das agregações ativas.
3. **Given** um benchmark reexecutado, **When** o usuário consulta a matriz comparativa (US-20c), as estatísticas por célula (US-20a) ou compara esse benchmark com outro (US-21), **Then** os números refletem exclusivamente a rodada mais recente — nunca uma soma ou mistura com rodadas anteriores.
4. **Given** um benchmark reexecutado, **When** o usuário verifica o banco de dados ou uma futura consulta ao histórico, **Then** as execuções, avaliações de qualidade e amostras de recurso da(s) rodada(s) anterior(es) continuam presentes, sem terem sido apagadas.
5. **Given** um benchmark reexecutado (rodada nova, elegível pra avaliação de qualidade), **When** o usuário dispara a avaliação de qualidade (US-22), **Then** só as execuções da rodada atual são classificadas/avaliadas — execuções elegíveis da rodada anterior não aparecem nas listas de elegíveis, mantidas ou avaliadas dessa chamada.

---

### User Story 2 - Retomar um benchmark interrompido sem perder progresso (Priority: P2)

Como usuário, quando uma execução de benchmark é interrompida no meio (ainda restam células pendentes daquela mesma rodada), quero que retomar a execução continue de onde parou, sem criar uma rodada nova nem separar nada do que já foi processado nessa rodada.

**Why this priority**: É a garantia de não-regressão do comportamento já existente hoje — uma nova rodada só deve começar quando a rodada atual está genuinamente terminada (nada pendente), nunca quando ela só foi interrompida no meio.

**Independent Test**: Interromper a execução de um benchmark com células ainda pendentes, retomar a execução, e confirmar que nenhuma execução já concluída daquela mesma rodada foi movida para "rodada anterior" ou recriada.

**Acceptance Scenarios**:

1. **Given** um benchmark com algumas células `COMPLETED` e outras ainda `PENDING` (execução interrompida no meio), **When** o usuário dispara a execução novamente, **Then** nenhuma rodada nova é criada — a execução continua processando as células pendentes da rodada atual normalmente, preservando as já concluídas como parte dela mesma.

---

### Edge Cases

- Benchmark nunca executado antes (nenhuma execução registrada ainda): disparar a execução se comporta exatamente como hoje — cria a primeira rodada, sem nenhuma rodada anterior para distinguir.
- Benchmark reexecutado múltiplas vezes seguidas (3ª, 4ª rodada...): cada disparo com a rodada atual terminada cria uma nova rodada distinta; todas as rodadas anteriores continuam preservadas e distinguíveis entre si (nunca só "atual" vs. "uma anterior" genérica).
- Reexecutar um benchmark não deve afetar execuções, avaliações ou métricas de nenhum outro benchmark — o efeito é sempre isolado ao benchmark que está sendo reexecutado.
- Volume de dados acumulado ao longo de muitas reexecuções: como nada é apagado, o benchmark acumula uma rodada a mais no banco a cada reexecução — comportamento aceito nesta versão (ver Assumptions); não há requisito de limpeza/expurgo automático de rodadas antigas.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Quando o usuário dispara a execução de um benchmark que já terminou de processar (nenhuma célula pendente restante da rodada atual — todas `COMPLETED` e/ou `FAILED`), o sistema MUST criar uma nova rodada de execuções, distinta e identificável separadamente das rodadas anteriores daquele benchmark.
- **FR-002**: Quando o usuário dispara a execução de um benchmark que ainda tem células pendentes da rodada atual (execução interrompida no meio), o sistema MUST NOT criar uma nova rodada nem separar nada — deve continuar processando as células pendentes da rodada atual normalmente (comportamento já existente, preservado).
- **FR-003**: A nova rodada de execuções criada MUST corresponder exatamente à configuração atual do benchmark (mesmos modelos × perfis × prompts × número de execuções) — mesmo comportamento de uma primeira execução.
- **FR-004**: O sistema MUST preservar integralmente as execuções de rodadas anteriores — incluindo respostas geradas, avaliações de qualidade (US-22) e amostras de consumo de recurso (US-15) associadas a elas — nunca apagando esses dados como efeito de uma reexecução.
- **FR-005**: O efeito de criar uma nova rodada MUST afetar exclusivamente o benchmark sendo reexecutado — nenhuma execução, avaliação ou métrica de outro benchmark é tocada.
- **FR-006**: Estatísticas, matriz comparativa, acompanhamento de progresso e comparações entre benchmarks que dependam de contagem ou agregação de execuções (US-20a, US-20b, US-20c, US-21, acompanhamento de progresso) MUST considerar exclusivamente a rodada mais recente de cada benchmark envolvido — rodadas anteriores existem no banco, mas ficam fora dessas agregações por padrão.
- **FR-007**: Exportações de resultados (US-18/US-19) MUST, por padrão, refletir apenas a rodada mais recente de um benchmark — mesmo critério de FR-006, para não expor uma mistura de rodadas como se fosse um resultado único e coerente.
- **FR-008**: A avaliação de qualidade (US-22) MUST considerar exclusivamente as execuções da rodada mais recente de um benchmark ao classificar elegibilidade e ao decidir o que já foi avaliado — execuções de rodadas anteriores nunca entram nas listas de elegíveis, mantidas ou avaliadas de uma chamada de avaliação feita depois de uma reexecução.

### Key Entities

- **Execution**: ganha um atributo que identifica a qual rodada de execução pertence dentro de um benchmark (ex.: um número de rodada incremental) — permite distinguir a rodada atual das anteriores sem apagar nada.
- **Rodada de execução ("run")**: o conjunto de execuções criado por uma chamada que (re)inicia a execução de um benchmark. Um benchmark pode ter várias rodadas ao longo do tempo; a mais recente é a "rodada atual" usada por padrão em estatísticas, matriz comparativa, comparações e exportações. Rodadas anteriores continuam persistidas, apenas fora dessas agregações padrão.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Depois de reexecutar um benchmark já concluído (sem alterar a configuração), o número de execuções da rodada atual por célula é sempre exatamente igual a `number_of_executions`, independentemente de quantas vezes o benchmark já foi reexecutado antes.
- **SC-002**: Estatísticas, matriz comparativa, comparações entre benchmarks, exportações e avaliação de qualidade calculadas depois de uma reexecução refletem exclusivamente a rodada mais recente — nunca uma mistura com rodadas anteriores do mesmo benchmark.
- **SC-003**: Retomar um benchmark interrompido no meio preserva 100% das execuções já concluídas daquela mesma rodada, sem criar uma rodada nova — zero perda ou fragmentação de progresso em execuções ainda em andamento.
- **SC-004**: Nenhuma execução, avaliação ou amostra de recurso de qualquer rodada — atual ou anterior — é apagada como efeito de uma reexecução.
- **SC-005**: Reexecutar um benchmark nunca afeta execuções, avaliações ou métricas de nenhum outro benchmark.

## Assumptions

- "Rodada terminada" é definida exatamente como hoje o sistema já distingue internamente: zero execuções `PENDING` restantes para aquele benchmark — mesmo critério que já decide, hoje, se `prepare_executions()` é chamado de novo ao disparar a execução.
- Este gap foi descoberto durante a US-20a e afeta, sem exceção, qualquer funcionalidade que agregue, classifique ou compare execuções (US-20a, US-20b, US-20c, US-21, US-22) e exportações (US-18/US-19) — todas passam a considerar só a rodada mais recente por padrão.
- Não há requisito, nesta versão, de expor uma forma de o usuário consultar/navegar explicitamente pelas rodadas anteriores de um benchmark (ex.: "ver histórico de rodadas") — elas ficam preservadas no banco para não perder dado, mas uma tela/endpoint dedicado a explorá-las é trabalho futuro, fora de escopo aqui, a menos que o usuário peça.
- Não há requisito de limpeza/expurgo automático de rodadas antigas (retenção ilimitada nesta versão) — se isso virar um problema de volume de dados no futuro, é uma US separada.
- Nenhuma mudança de contrato de API é esperada nos endpoints já existentes além do filtro implícito por "rodada atual" (FR-006/FR-007) — o comportamento de reexecução já é disparado pela mesma ação de "executar" já existente.
