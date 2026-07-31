# Feature Specification: Iniciar Execução de Benchmark

**Feature Branch**: `feature-US10-Iniciar_Execucao_de_Benchmark`

**Created**: 2026-07-13

**Status**: Draft

**Input**: User description: "US-10 — Iniciar Execução de Benchmark (EP-03). Como usuário do framework, quero iniciar a execução de um benchmark a partir de uma configuração, para coletar as métricas dos modelos nos perfis definidos. Critérios de aceitação (backlog oficial, EP-03/US-10): (1) A execução monta a matriz modelos × perfis × prompts × N corretamente; (2) Cada inferência é disparada via API Ollama dentro do container restrito; (3) O progresso geral é reportado (células concluídas / total); (4) Ao final, todos os resultados estão persistidos e associados à configuração. Contexto adicional combinado com o usuário: a US-10 depende de US-14, US-15 e US-17 (coleta/persistência de métricas), que um colega de equipe está implementando em paralelo na mesma sprint; a intenção original era adiantar apenas o fluxo de execução (perfil → container → prompts) e plugar as métricas depois. Investigação do código atual revelou que boa parte do fluxo de execução (matriz modelos × prompts × N, disparo via API Ollama, progresso, persistência por repetição) já existe em `benchmarks/services/benchmark_executor.py`, exposto em `POST /api/v1/benchmarks/benchmark/{id}/executar/`, e que US-14/US-15 (métricas de latência e de RAM/CPU) já estão integradas a esse fluxo — diferente do que se assumia. A lacuna real frente aos critérios oficiais da US-10 é que essa execução hoje NÃO usa nenhum perfil de hardware: `BenchmarkConfig` não tem vínculo com `HardwareProfile`, e `BenchmarkExecutor` chama a API Ollama diretamente, sem qualquer restrição de CPU/RAM via Docker — o mecanismo de restrição (`ExecutorDeContainer`, da US-11) existe mas está isolado em `execucao_benchmark/`, desconectado da execução real de benchmark. Decisão do usuário: o escopo desta spec é integrar o perfil de hardware ao fluxo de execução já existente (não recriar do zero, não apenas documentar o que já existe)."

## Clarifications

### Session 2026-07-13

- Q: Dado que a execução de benchmark (sem restrição de hardware) já existe, qual deve ser o escopo real da spec da US-10? → A: Integrar `HardwareProfile` ao fluxo de execução já existente — adicionar perfil(s) de hardware à configuração do benchmark e fazer cada inferência rodar sob a restrição de CPU/RAM do perfil correspondente, reaproveitando o mecanismo de container restrito da US-11, em vez de recriar o fluxo de execução do zero ou apenas documentar o que já existe.
- Q: O `BenchmarkExecutor` já existente suporta estratégias de execução paralela (`PARALLEL_2`, `PARALLEL_4`, `PARALLEL_MAX`). Quando a execução envolve containers restritos por perfil de hardware, essas estratégias devem continuar disponíveis? → A: Não — a execução MUST ser estritamente sequencial sempre que envolver perfis de hardware; apenas uma inferência restrita roda por vez no host, para não contaminar a simulação com containers concorrentes disputando recursos reais fora dos seus próprios cgroups.
- Q: Existe um número máximo de perfis de hardware que podem ser associados a um único benchmark (dado que, diferente dos modelos, o backlog não define um teto e a execução agora é sequencial)? → A: Sim — limite de 5 perfis por benchmark, definido como um parâmetro configurável (não um valor fixo no código), para facilitar aumentar ou reduzir esse teto no futuro sem exigir mudança estrutural.
- Q: Uma célula que falha por limite de memória (OOM) imposto pelo perfil deve seguir as mesmas retentativas automáticas já usadas para outras falhas (rede, timeout do Ollama)? → A: Não — falha por OOM não tem retentativa; a célula é marcada como falha imediatamente na primeira ocorrência, já que é uma consequência determinística do perfil escolhido (tentar de novo com o mesmo perfil falharia da mesma forma).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Associar Perfis de Hardware ao Benchmark (Priority: P1)

O usuário associa um ou mais perfis de hardware já cadastrados a uma configuração de benchmark, para definir sob quais restrições de recursos os modelos serão testados.

**Why this priority**: É pré-requisito para tudo o mais nesta US — sem um perfil associado, não há "restrição" a aplicar durante a execução, e a matriz de execução (critério oficial #1) fica incompleta por faltar a dimensão de perfis.

**Independent Test**: Pode ser testado de forma independente associando um ou mais perfis existentes a uma configuração de benchmark e verificando que a configuração passa a listar esses perfis.

**Acceptance Scenarios**:

1. **Given** uma configuração de benchmark em rascunho e ao menos um perfil de hardware cadastrado, **When** o usuário associa esse perfil à configuração, **Then** o perfil passa a fazer parte da configuração e é retornado ao consultar a configuração.
2. **Given** uma configuração de benchmark, **When** o usuário tenta associar dois ou mais perfis de hardware, **Then** todos os perfis informados são associados à configuração.
3. **Given** uma configuração de benchmark sem nenhum perfil associado, **When** o usuário tenta iniciar a execução, **Then** o sistema rejeita o início da execução informando que ao menos um perfil de hardware é obrigatório.

---

### User Story 2 - Executar a Matriz Completa Sob Restrição de Hardware (Priority: P1)

O usuário inicia a execução de um benchmark configurado e o sistema dispara cada combinação de modelo, perfil de hardware e prompt (repetida N vezes) como uma inferência isolada, restrita aos limites de CPU e RAM do perfil correspondente.

**Why this priority**: É o objetivo central da US e o critério de aceitação oficial mais importante — sem isso, os resultados coletados não simulam de fato um dispositivo edge, invalidando o propósito do benchmark.

**Independent Test**: Pode ser testado de forma independente iniciando a execução de um benchmark com 1 modelo, 2 perfis de hardware distintos e 1 prompt, e verificando que são geradas execuções para cada combinação modelo × perfil × prompt × N, cada uma sob o limite de recursos do respectivo perfil.

**Acceptance Scenarios**:

1. **Given** uma configuração de benchmark válida com modelos, perfis de hardware e prompts definidos, **When** o usuário inicia a execução, **Then** o sistema monta a matriz completa (modelo × perfil × prompt × N) e dispara uma inferência via API Ollama para cada célula.
2. **Given** uma célula da matriz em execução, **When** a inferência é disparada, **Then** ela roda sob restrição de CPU e RAM equivalente ao perfil de hardware daquela célula, e não excede os limites definidos pelo perfil.
3. **Given** um perfil de hardware com RAM insuficiente para o modelo selecionado, **When** a inferência daquela célula é executada e o limite de memória é excedido, **Then** a célula é registrada como falha (sem interromper as demais células do benchmark).

---

### User Story 3 - Acompanhar o Progresso da Execução (Priority: P2)

O usuário consulta o progresso geral de uma execução de benchmark em andamento, para saber quantas células já foram concluídas em relação ao total da matriz.

**Why this priority**: É um critério de aceitação explícito do backlog e dá visibilidade sobre uma operação que pode ser longa, mas não bloqueia a execução em si — por isso vem depois das duas histórias centrais.

**Independent Test**: Pode ser testado de forma independente iniciando uma execução e consultando o endpoint de progresso, verificando que o número de células concluídas aumenta conforme a execução avança e que o total reflete a matriz completa (incluindo a dimensão de perfis).

**Acceptance Scenarios**:

1. **Given** uma execução de benchmark em andamento, **When** o usuário consulta o progresso, **Then** o sistema retorna o número de células concluídas e o total de células da matriz (modelo × perfil × prompt × N).
2. **Given** uma execução de benchmark concluída, **When** o usuário consulta o progresso, **Then** o sistema indica 100% de conclusão e o status final do benchmark.

---

### User Story 4 - Persistir e Associar os Resultados à Configuração (Priority: P2)

Ao final da execução, todos os resultados de cada célula (incluindo o perfil de hardware usado) ficam persistidos e associados à configuração do benchmark que os originou.

**Why this priority**: Garante que os resultados sejam rastreáveis e reproduzíveis — é um critério de aceitação explícito do backlog, mas depende logicamente das histórias anteriores (a execução precisa ter rodado sob um perfil para poder registrar qual foi usado).

**Independent Test**: Pode ser testado de forma independente executando um benchmark até a conclusão e verificando que cada resultado persistido referencia a configuração, o modelo, o perfil de hardware e o prompt correspondentes.

**Acceptance Scenarios**:

1. **Given** uma execução de benchmark concluída, **When** o usuário consulta os resultados, **Then** cada resultado individual (por célula e repetição) referencia explicitamente qual perfil de hardware foi usado naquela inferência.
2. **Given** uma execução de benchmark concluída, **When** o usuário consulta os resultados, **Then** todos os resultados continuam acessíveis mesmo após o encerramento e limpeza dos containers usados durante a execução.

---

### Edge Cases

- O que acontece ao iniciar a execução de um benchmark sem nenhum perfil de hardware associado? → O início da execução é rejeitado com mensagem clara (ver User Story 1, cenário 3).
- O que acontece se o mecanismo de restrição de container (Docker) não estiver disponível no host no momento da execução? → A execução não é iniciada; o sistema informa que o ambiente de restrição de hardware está indisponível.
- O que acontece se uma célula específica falhar por limite de memória (OOM) imposto pelo perfil? → Essa célula é marcada como falha com o motivo registrado, sem retentativa automática (falha determinística); as demais células do benchmark continuam normalmente (não interrompem o benchmark inteiro).
- O que acontece se um perfil de hardware associado ao benchmark for excluído depois que a execução já foi concluída? → Os resultados já persistidos continuam íntegros e acessíveis, consistente com a garantia já existente da US-03 (exclusão de perfil não apaga histórico de execuções).
- O que acontece ao tentar iniciar a execução de um benchmark que já está em andamento? → O sistema rejeita a nova tentativa, informando que o benchmark já está em execução (comportamento já existente, preservado por esta US).
- O que acontece se o usuário solicitar uma estratégia de execução paralela (ex.: `PARALLEL_2`) para um benchmark com perfis de hardware associados? → O sistema ignora a estratégia paralela solicitada e executa a matriz de forma estritamente sequencial, já que perfis de hardware exigem isolamento total das inferências restritas no host (ver Clarifications).
- O que acontece ao tentar associar mais perfis de hardware do que o limite configurado (padrão: 5) a um benchmark? → A associação é rejeitada com mensagem clara indicando o limite máximo vigente.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir associar um ou mais perfis de hardware existentes a uma configuração de benchmark, respeitando um limite máximo de perfis por benchmark. O limite MUST ser definido como um parâmetro configurável (não um valor fixo espalhado pelo código), com valor inicial de 5 perfis, para permitir ajuste futuro sem mudança estrutural.
- **FR-002**: O sistema MUST exigir ao menos um perfil de hardware associado à configuração antes de permitir o início da execução; configurações sem perfil MUST ser rejeitadas com mensagem clara.
- **FR-003**: Ao iniciar a execução, o sistema MUST montar a matriz completa de células combinando cada modelo, cada perfil de hardware e cada prompt da configuração, repetida pelo número de execuções (N) definido.
- **FR-004**: Cada inferência disparada durante a execução MUST rodar sob restrição de CPU e RAM equivalente ao perfil de hardware da respectiva célula, reaproveitando o mecanismo de restrição via container já existente (US-11).
- **FR-005**: O sistema MUST detectar quando uma célula é interrompida por falta de memória (OOM) imposta pelo limite do perfil, registrar essa célula como falha com o motivo, e continuar processando as demais células do benchmark. Diferente de outras falhas (ex.: rede, timeout do Ollama), uma falha por OOM MUST NOT ser retentada — a célula é marcada como falha na primeira ocorrência, já que o resultado é determinístico para aquele par modelo/perfil.
- **FR-006**: O sistema MUST reportar o progresso geral da execução (células concluídas / total), refletindo o total real da matriz incluindo a dimensão de perfis de hardware.
- **FR-007**: Ao final da execução, todos os resultados MUST estar persistidos e cada resultado individual MUST referenciar explicitamente a configuração, o modelo, o perfil de hardware, o prompt e o número da repetição correspondentes.
- **FR-008**: A execução MUST continuar coletando as métricas de latência/throughput e de consumo de RAM/CPU já implementadas (US-14, US-15) para cada célula, agora também sob a restrição de recursos do perfil correspondente.
- **FR-009**: O sistema MUST impedir o início de uma nova execução para um benchmark que já esteja em execução (comportamento existente, preservado).
- **FR-010**: Toda a matriz de execução MUST rodar de forma que cada inferência restrita seja isolada das demais (uma célula não pode interferir na restrição de recursos aplicada a outra).
- **FR-011**: Quando a configuração do benchmark possuir perfil(s) de hardware associado(s), a execução MUST processar as células estritamente de forma sequencial — apenas uma inferência restrita roda por vez no host. As estratégias de execução paralela já existentes no executor (ex.: `PARALLEL_2`, `PARALLEL_4`, `PARALLEL_MAX`) MUST ser desconsideradas para esses benchmarks, independentemente da estratégia solicitada.

### Key Entities

- **HardwareProfile** (app `hardware_profiles`, entidade existente desde US-01): perfil de hardware com nome, vCPUs e RAM. Passa a ser associável a uma `BenchmarkConfig` como parte desta US.
- **BenchmarkConfig** (app `benchmarks`, entidade existente): configuração de um benchmark — nome, modelos SLM selecionados, prompts, parâmetros de geração, número de execuções. Ganha, nesta US, uma associação com um ou mais `HardwareProfile`.
- **Execution** (app `benchmarks`, entidade existente): registro de uma célula da matriz de execução (modelo + prompt + tentativa). Ganha, nesta US, uma referência ao `HardwareProfile` usado naquela célula, tornando-se o registro de modelo + perfil + prompt + tentativa exigido pelo critério de aceitação oficial.
- **Restrição de Container** (mecanismo existente desde US-11, hoje isolado em `execucao_benchmark`): aplica limites de CPU/RAM via Docker/cgroups a uma execução. Passa a ser acionado pelo fluxo real de execução de benchmark nesta US, em vez de operar isoladamente.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% das tentativas de iniciar uma execução sem nenhum perfil de hardware associado são rejeitadas sem iniciar nenhuma célula.
- **SC-002**: Para um benchmark com M modelos, P perfis, K prompts e N repetições, exatamente M × P × K × N células são criadas e processadas na execução.
- **SC-003**: 100% das células executadas ficam associadas, em seus resultados persistidos, ao perfil de hardware sob o qual rodaram.
- **SC-004**: Uma célula cujo perfil de hardware não comporta o modelo (RAM insuficiente) é registrada como falha por limite de recursos, sem impedir a conclusão das demais células do benchmark.
- **SC-005**: O progresso reportado durante a execução reflete corretamente o total real de células (incluindo a dimensão de perfis) em qualquer ponto da execução.
- **SC-006**: 100% das tentativas de associar mais perfis de hardware do que o limite configurado (padrão: 5) são rejeitadas sem alterar a configuração do benchmark.

## Assumptions

- O fluxo de execução (matriz modelo × prompt × N, disparo via API Ollama, relatório de progresso, persistência por repetição) já existe em `benchmarks/services/benchmark_executor.py` e é reaproveitado — esta US estende esse fluxo com a dimensão de perfil de hardware, não o recria.
- A coleta de métricas de latência/throughput (US-14) e de consumo de RAM/CPU (US-15) já está integrada ao fluxo de execução existente; esta US preserva essa coleta e não a duplica nem a reimplementa.
- A persistência estruturada de resultados (US-17) é, em grande parte, já satisfeita pelo modelo `Execution` existente; esta US complementa esse registro adicionando a referência ao perfil de hardware usado em cada célula.
- A matriz de execução é o produto cartesiano completo entre modelos, perfis de hardware e prompts selecionados na configuração (todo modelo roda em todo perfil, com todo prompt) — não há, nesta US, seleção granular de combinações específicas a excluir.
- O mecanismo de restrição via container (US-11, `ExecutorDeContainer`) é reaproveitado como base para aplicar as restrições de CPU/RAM por perfil; a forma exata de conectar esse mecanismo às chamadas da API Ollama (ex.: um container por célula vs. um container por perfil) é uma decisão técnica de implementação, resolvida na fase de planejamento, não nesta especificação.
- Tratamento avançado de falhas (timeout configurável por inferência, distinção fina entre tipos de falha) é escopo da US-12 e US-13 — esta US cobre apenas a detecção básica de falha por limite de memória (OOM) exigida pelo critério de aceitação da própria US-11/US-10, sem implementar timeout configurável.
- Sem interface frontend nesta US — implementação exclusiva no backend via API REST, consistente com as demais US implementadas via SDD neste projeto.
- Sem autenticação nesta US — consistente com as demais US do projeto até o momento.
- Benchmarks já existentes no banco (criados antes desta US, sem perfil associado) não são migrados automaticamente com um perfil — a exigência de "ao menos um perfil" (FR-002) se aplica ao tentar iniciar a execução, não retroativamente à criação da configuração.
