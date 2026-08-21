# Research: Matriz Comparativa e Fronteira de Pareto (Dados)

## 1. Algoritmo de dominância de Pareto

**Decision**: Implementação direta O(n²) — para cada célula participante, comparar contra todas as outras células participantes; uma célula é Pareto-ótima se nenhuma outra a domina (dominância estrita: ao menos tão boa em todos os eixos usados e estritamente melhor em pelo menos um). Sem biblioteca de otimização (`scipy.spatial`, `pygmo`, etc.).

**Rationale**: O número de combinações modelo × perfil por benchmark é pequeno (o projeto limita a até 3 modelos por benchmark, US-05; perfis de hardware são poucos e reutilizados) — O(n²) é irrelevante nessa escala. Adicionar uma biblioteca de otimização multiobjetivo pra um problema de dezenas de pontos contraria o Princípio VI (YAGNI).

**Alternatives considered**:
- Algoritmos de fronteira de Pareto O(n log n) (ex.: skyline query) — desnecessário na escala do projeto, complexidade de implementação não se paga.

## 2. Direção de "melhor" por eixo

**Decision**: Latência menor é melhor; qualidade maior é melhor; recurso (RAM pico) menor é melhor. Internamente, cada eixo é convertido pra uma "pontuação de bondade" (`-latência`, `qualidade`, `-recurso`) antes de comparar, unificando a regra de dominância pra "maior é sempre melhor" em todos os eixos convertidos.

**Rationale**: Reflete o significado real de cada métrica no domínio do projeto (framework de benchmark de SLMs em edge: menos tempo, mais qualidade, menos recurso consumido = melhor trade-off). A conversão pra "bondade" simplifica o código de comparação (uma regra só, sem `if` por eixo).

**Alternatives considered**: Comparação com sinal por eixo espalhada pelo código de dominância — mais propensa a erro (fácil inverter um sinal sem perceber); a conversão centralizada é mais simples de testar isoladamente.

## 3. Quais eixos entram no cálculo (2 vs. 3), decisão de `/speckit-clarify`

**Decision**: Se nenhuma célula do benchmark tem qualidade disponível, o cálculo usa 2 eixos (latência × recurso) pra todas as células com esses 2 dados. Se ao menos uma célula tem qualidade, o cálculo usa 3 eixos, e só participam dele as células com os 3 eixos disponíveis — células sem qualidade nesse caso ficam de fora do cálculo (não caem pra 2 eixos individualmente), confirmado no `/speckit-clarify` desta feature.

**Rationale**: Comparar uma célula avaliada (3 eixos) com uma não avaliada (2 eixos) na mesma fronteira seria uma comparação incoerente — a célula não avaliada teria "menos chances de perder" (menos critérios pra ser dominada em) só por falta de dado, não por ser genuinamente melhor. Excluir do cálculo é mais correto estatisticamente do que misturar critérios diferentes na mesma comparação.

**Alternatives considered**: Cair pra 2 eixos pra todo o benchmark assim que qualquer célula estiver sem qualidade — rejeitado explicitamente no `/speckit-clarify` (descartaria informação de qualidade já disponível pras células avaliadas).

## 4. Generalização da regra de eixo faltante pra latência/recurso indisponíveis

**Decision**: A mesma regra do item 3 (célula fica de fora do cálculo de Pareto se lhe faltar qualquer um dos eixos escolhidos) se aplica também quando faltam latência (célula só com execuções cold-start, sem amostra warm — mesmo sinal `has_sufficient_warm_samples` já usado em US-13b/US-20b) ou recurso (amostragem indisponível na plataforma, US-15b) — não só quando falta qualidade. O spec.md trata explicitamente o caso de qualidade parcial; esta é a extensão natural do mesmo princípio pros outros dois eixos, pra manter o cálculo consistente.

**Rationale**: FR-004/FR-005/FR-006 descrevem o princípio geral ("só participam do cálculo as células com os eixos usados disponíveis") a partir do caso de qualidade — generalizar evita tratar `latência ausente` como um caso especial não coberto, que quebraria a mesma garantia de não comparar critérios desiguais.

**Alternatives considered**: Tratar célula sem amostra warm como `status: sem_dados` (igual a zero execuções `COMPLETED`) — rejeitado: são estados diferentes (a célula TEM execuções concluídas, só não tem amostra warm o suficiente pra latência confiável); misturar os dois status perderia essa distinção, que já é relevante em outras partes do sistema (US-13b).

## 5. Métrica de "recurso" usada no eixo do Pareto

**Decision**: RAM pico (`peak_ram_mb`, de `AnalyticsService.aggregate_resource_usage`) — já documentado como Assumption no spec.md.

**Rationale**: É a métrica de footprint mais direta já calculada pelo sistema; CPU%/clock/temperatura continuam expostos na célula como informação complementar, sem entrar no cálculo de Pareto nesta versão (spec.md Assumptions).

**Alternatives considered**: Métrica composta (RAM + CPU normalizados) — mais complexa de definir e testar sem pedido explícito do backlog ou do usuário; YAGNI.
