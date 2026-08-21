# Research: Testes Estatísticos de Comparação entre Benchmarks

Nenhum item ficou `NEEDS CLARIFICATION` no Technical Context. Decisões abaixo.

## 1. Implementação do Mann-Whitney U sem dependência nova

**Decision**: Implementar Mann-Whitney U "na mão" com `statistics`/`math` (stdlib):
1. Combinar as duas amostras, ordenar, atribuir rank a cada valor (rank médio em caso de empate).
2. `R1` = soma dos ranks da amostra A. `U1 = R1 - n1*(n1+1)/2`. `U2 = n1*n2 - U1`.
3. Estatística reportada: `U = min(U1, U2)`.
4. P-valor via **aproximação normal** (padrão da área para `n1`/`n2` não-minúsculos): `mean_U = n1*n2/2`, `std_U = sqrt(n1*n2*(n1+n2+1)/12)`, `z = (U - mean_U) / std_U`, `p = 2 * (1 - Φ(|z|))`, onde `Φ` é a CDF normal padrão — calculável com `0.5 * (1 + math.erf(z / math.sqrt(2)))`, sem precisar de `scipy.stats.norm`.
5. Tamanho de efeito: correlação rank-biserial, `r = 1 - (2*U) / (n1*n2)` — varia de -1 a 1, interpretação direta (0 = sem diferença, próximo de ±1 = diferença grande).

**Rationale**: `scipy.stats.mannwhitneyu` faria isso em uma chamada, mas adicionar `scipy` (que traz `numpy` junto) só para uma função é desproporcional pro que o Princípio VI (Simplicidade, YAGNI) da constitution pede — a aproximação normal é matemática simples, bem documentada, testável com casos conhecidos, e cobre exatamente o que os critérios de aceite pedem (estatística, p-valor, tamanho de efeito).

**Alternatives considered**:
- `scipy.stats.mannwhitneyu` — rejeitado por peso de dependência desproporcional (research.md busca a opção mais simples que atende ao requisito).
- Implementar a distribuição exata de Mann-Whitney (tabelas U) em vez da aproximação normal — rejeitado: mais complexo de implementar e testar, e a aproximação normal já é o método padrão usado na prática para amostras de tamanho razoável (as amostras aqui são N configurável pelo usuário via US-07, tipicamente ≥5).

## 2. Correção por empates (ties) na variância

**Decision**: Não aplicar correção de empates na fórmula de `std_U` nesta primeira versão — usar a fórmula sem correção (`sqrt(n1*n2*(n1+n2+1)/12)`).

**Rationale**: A correção de empates deixa o p-valor um pouco mais preciso quando há muitos valores repetidos entre as duas amostras, mas latência é uma medida contínua (segundos, várias casas decimais) — empates exatos são raros na prática. Adicionar a correção agora seria complexidade sem benefício prático medível (Princípio VI). Pode ser revisitado se, na prática, aparecerem muitos empates.

**Alternatives considered**: Implementar a correção completa de empates — rejeitado por ora, motivo acima.

## 3. Limiar de significância

**Decision**: `p < 0.05` (já registrado como Assumption na spec).

**Rationale**: Padrão convencional da área, sem indicação em contrário no backlog.

## 4. Onde calcular a mediana usada na "descrição em termos práticos"

**Decision**: Reaproveitar `AnalyticsService.calculate_statistics()["latency_seconds"]["median"]` (já existe, da US-20a) para as duas amostras, em vez de recalcular mediana separadamente dentro do teste estatístico.

**Rationale**: `_compare_performance()` já chama `calculate_statistics()` para cada lado (US-21 existente); a mediana de cada um já está disponível ali. `mann_whitney_u()` fica focado só no teste em si (recebe as duas listas de tempos warm como parâmetro), sem duplicar cálculo de mediana.

**Alternatives considered**: Calcular mediana dentro de `mann_whitney_u()` também — rejeitado, duplicaria lógica já existente e testada (US-20a).
