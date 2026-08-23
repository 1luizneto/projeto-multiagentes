# Feature Specification: Agregação Estatística de Repetições por Célula

**Feature Branch**: `feature-US20a_20b_20c`

**Backlog**: EP-05 / US-20 (referenciada como "US-20a" no plano de sprints, mesma story) — Agregar repetições estatisticamente

**Created**: 2026-08-20

**Status**: Draft

**Input**: User description: "vamos começar com a US20a, já to na branch que eu vou fazer as 3 US, mas fazendo uma de cada vez" — backlog: "Como sistema, quero agregar as N repetições por célula em mediana, IQR e p95, para representar a distribuição em vez de um número único. Critérios de aceitação: (1) Para cada célula são calculados mediana, IQR (ou quartis) e p95; (2) A média não é usada como métrica principal de latência (pode constar como secundária); (3) As execuções de warm-up descartadas não entram na agregação."

**Relação com implementação existente**: `AnalyticsService.calculate_statistics()` já existe e já cobre parte do critério 3 (exclusão de cold start/warm-up, herdada da US-13b) e parte do critério 1 (`p95` já calculado). Esta spec preenche as lacunas: mediana e IQR ausentes, e a agregação hoje mistura todas as execuções do benchmark inteiro num único bloco — não separa por célula (modelo × perfil de hardware × prompt), como o critério de aceite exige.

**Escopo desta implementação**: backend apenas (serviço de agregação + resposta da API já existente). Nenhuma tela nova — a forma como o frontend eventualmente exibe essas estatísticas fica fora desta entrega.

## Clarifications

### Session 2026-08-20

- Q: Quando um benchmark é reexecutado (algumas células falharam, o usuário conserta e roda de novo), as estatísticas de uma célula devem considerar todas as execuções `COMPLETED`/warm existentes (mesmo de tentativas anteriores) ou só as da execução mais recente? → A: Fora de escopo desta spec — a agregação usa todas as execuções `COMPLETED`/warm que existem pra célula, não importa de qual tentativa vieram. Reexecução limpa/isolada é um gap de backlog separado (sugerido como futuro `EP-03 / US-11c — Reexecução limpa de benchmark`), não resolvido aqui.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ver estatísticas de latência separadas por célula (Priority: P1)

Como responsável por analisar um benchmark com múltiplos modelos, perfis de hardware e/ou prompts, eu quero ver a mediana, o IQR e o p95 de latência calculados **separadamente para cada combinação de modelo, perfil de hardware e prompt** (célula), e não misturados num único número pro benchmark inteiro, para poder avaliar corretamente o comportamento de cada modelo em cada cenário.

**Why this priority**: É o núcleo da US — sem separar por célula, qualquer estatística calculada (mediana, IQR, p95 ou mesmo o p95 que já existe hoje) mistura populações diferentes (ex.: latência do modelo A com a do modelo B) e não representa nada útil de verdade.

**Independent Test**: Pode ser testado isoladamente criando um benchmark com 2 modelos, 1 perfil e 1 prompt, com N repetições completas (warm) para cada modelo, e verificando que a resposta de resultados traz um bloco de estatísticas por célula (uma por modelo), cada um com sua própria mediana/IQR/p95 — e não um único bloco global misturando os dois modelos.

**Acceptance Scenarios**:

1. **Given** um benchmark com 2 modelos, 1 perfil de hardware e 1 prompt, cada um com N execuções `COMPLETED` e warm, **When** os resultados são consultados, **Then** a resposta traz duas células distintas (uma por modelo), cada uma com sua própria mediana, IQR e p95 calculados só a partir das execuções daquela célula.
2. **Given** um benchmark com 1 modelo, 2 perfis de hardware e 1 prompt, **When** os resultados são consultados, **Then** a resposta traz duas células distintas (uma por perfil), sem misturar as latências dos dois perfis.
3. **Given** uma célula com N execuções completas e warm, **When** as estatísticas são calculadas, **Then** o resultado inclui mediana, IQR (ou Q1/Q3) e p95 dessa célula.

---

### User Story 2 - Mediana como referência principal, média como secundária (Priority: P2)

Como responsável por analisar os resultados, eu quero que a mediana (não a média) seja a métrica de latência tratada como principal em cada célula, com a média disponível apenas como informação complementar, para que outliers pontuais (ex.: uma repetição anormalmente lenta) não distorçam minha leitura do comportamento típico do modelo.

**Why this priority**: Refina a apresentação da User Story 1 — o sistema já fica correto e útil sem isso (a mediana já estaria disponível), mas esse critério do backlog existe justamente pra evitar que a média (mais sensível a outliers) continue sendo lida como "a" métrica de latência.

**Independent Test**: Pode ser testado isoladamente inspecionando a estrutura da resposta de estatísticas de uma célula e confirmando que a mediana aparece como a métrica central/em destaque, com a média presente mas identificável como secundária (ex.: agrupada separadamente, não como o primeiro/único número reportado).

**Acceptance Scenarios**:

1. **Given** uma célula com execuções completas e warm, incluindo uma repetição com latência muito acima das demais (outlier), **When** as estatísticas são calculadas, **Then** a mediana reportada reflete o comportamento típico da célula (pouco afetada pelo outlier), e a média (mais afetada) continua disponível, mas marcada como métrica secundária.

### Edge Cases

- O que acontece com uma célula que só tem a execução de cold start completa, sem nenhuma execução warm (ex.: todas as repetições warm falharam)? → Sem amostra warm suficiente, mediana/IQR/p95 dessa célula não podem ser calculados de forma significativa; o sistema já sinaliza isso hoje (`has_sufficient_warm_samples`) e essa spec mantém esse comportamento por célula.
- O que acontece com uma célula com só 1 execução warm válida? → Mediana e p95 caem no próprio valor único; IQR fica 0 (Q1 = Q3 = o único valor) — não é um erro, só uma amostra pequena demais pra ter dispersão.
- O que acontece com células cujas execuções ainda estão `PENDING` ou `RUNNING` (benchmark não terminou)? → Só execuções `COMPLETED` e warm entram na agregação (comportamento já existente, herdado da US-13b); células sem nenhuma execução completa aparecem sem estatísticas calculáveis.
- O que acontece com um benchmark que tem só 1 modelo, 1 perfil e 1 prompt (uma célula só)? → Continua funcionando normalmente — é só o caso particular de "1 célula", a agregação por célula não deve ficar mais pobre nem exigir múltiplas combinações pra funcionar.
- O que acontece se um benchmark for reexecutado depois de já ter execuções `COMPLETED`/`FAILED` de uma tentativa anterior? → Fora de escopo (ver Clarifications) — a agregação usa todas as execuções `COMPLETED`/warm existentes da célula, sem distinguir de qual tentativa vieram; isolar reexecuções é tratado como um gap de backlog separado.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST calcular, para cada célula (combinação de modelo, perfil de hardware e prompt dentro de um benchmark), a mediana da latência das execuções `COMPLETED` e warm (não-cold-start) daquela célula.
- **FR-002**: O sistema MUST calcular, para cada célula, o IQR (ou os quartis Q1/Q3) da latência das execuções `COMPLETED` e warm daquela célula.
- **FR-003**: O sistema MUST continuar calculando o p95 de latência por célula (comportamento já existente, agora aplicado por célula em vez de ao benchmark inteiro).
- **FR-004**: O sistema MUST apresentar as estatísticas de cada célula separadamente — nenhuma estatística de latência deve misturar execuções de células diferentes (modelo, perfil ou prompt distintos).
- **FR-005**: O sistema MUST continuar excluindo as execuções de cold start/warm-up da agregação estatística de cada célula (comportamento já existente da US-13b, aplicado agora por célula).
- **FR-006**: O sistema MUST manter a média disponível na resposta de cada célula, mas identificável como métrica secundária, não como a estatística principal de latência.
- **FR-007**: Para uma célula sem nenhuma execução warm válida, o sistema MUST sinalizar claramente que não há amostra suficiente para essa célula, em vez de omitir a célula silenciosamente ou reportar um valor zerado sem explicação.

### Key Entities

- **Célula**: combinação única de modelo, perfil de hardware e prompt dentro de um benchmark — é o nível em que as N repetições configuradas (US-07) são executadas e, agora, agregadas estatisticamente.
- **Execução (Execution)**: uma repetição individual dentro de uma célula; já existe no sistema (status, tempo de resposta, se é cold start). Não é alterada por esta feature — é o dado de entrada da agregação.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Para um benchmark com múltiplas células (modelos/perfis/prompts diferentes), 100% das estatísticas de latência reportadas (mediana, IQR, p95) são específicas de uma célula — nenhuma mistura execuções de células diferentes.
- **SC-002**: Um usuário analisando um benchmark com um outlier pontual numa célula consegue identificar o comportamento típico dessa célula pela mediana, sem precisar calcular isso manualmente a partir dos dados crus.
- **SC-003**: 100% das células com pelo menos uma execução warm válida têm mediana, IQR e p95 calculados; 100% das células sem amostra warm válida são sinalizadas explicitamente como tal.

## Assumptions

- "Descartar as execuções de warm-up" (critério 3 do backlog) já foi resolvido pela US-13b: existe exatamente uma execução de cold start por célula, excluída da agregação principal — esta spec não reabre essa decisão, só aplica o mesmo filtro agora por célula em vez de para o benchmark inteiro.
- `AnalyticsService.calculate_statistics()` continua existindo como o cálculo de estatísticas de um conjunto homogêneo de execuções (hoje usado tanto para uma célula quanto, incidentalmente, para um benchmark inteiro em `generate_results()` e para comparação de benchmarks em US-21); esta spec não exige remover esse método, só passa a chamá-lo por célula em vez de com todas as execuções do benchmark de uma vez, no endpoint de resultados.
- O impacto desta mudança sobre `benchmark_comparison_service.py` (US-21, que hoje chama a agregação com todas as execuções do benchmark misturadas) fica fora do escopo desta spec — é tratado como uma decisão de implementação a avaliar no plano técnico, não uma mudança de comportamento exigida aqui.
- "IQR (ou quartis)" — o backlog aceita as duas formas; a spec não define qual delas expor na resposta, fica como decisão de implementação (plano técnico) reportar o IQR como um único número, os dois quartis, ou ambos.
