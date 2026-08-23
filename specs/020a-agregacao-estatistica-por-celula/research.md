# Research: Agregação Estatística de Repetições por Célula

Nenhum item ficou `NEEDS CLARIFICATION` no Technical Context. As decisões técnicas abaixo foram resolvidas por inspeção direta do código existente.

## 1. Como calcular mediana e IQR

**Decision**: `statistics.median(times)` e `statistics.quantiles(times, n=4)` (ambos da stdlib `statistics`, já importada em `analytics_service.py`). IQR = `Q3 - Q1`, onde `Q1, Q3 = statistics.quantiles(times, n=4)[0], statistics.quantiles(times, n=4)[2]`.

**Rationale**: Zero dependência nova — `statistics` já é usada no mesmo arquivo pra `mean`/`stdev`. `quantiles(n=4)` é o jeito idiomático em Python 3.8+ de obter quartis, evitando reimplementar cálculo de percentil manualmente (como já é feito hoje só pro p95, na mão, com `math.ceil`).

**Alternatives considered**: `numpy.percentile` — rejeitado, adicionaria uma dependência pesada só pra isso quando a stdlib já resolve; manter o cálculo manual de p95 (`math.ceil`) só pra ficar consistente — rejeitado, `statistics.quantiles` é mais legível e já cobre o caso, mas o p95 manual existente é mantido como está (não é escopo desta feature mexer nele, já funciona).

## 2. Como expor a resposta por célula sem quebrar o contrato documentado do endpoint

**Decision**: `GET /benchmarks/{id}/resultados/` ganha uma chave nova, `"cells"` (lista, uma entrada por combinação modelo×perfil×prompt com pelo menos 1 execução), cada uma com identificação da célula (`model_id`, `model_name`, `hardware_profile_id`, `hardware_profile_name`, `prompt_id`, `prompt_label`) + as estatísticas de latência daquela célula (mediana, IQR, p95, mean/std_dev como secundários, mesma forma que `calculate_statistics()` já retorna, hoje estendida). O bloco `"analytics"` existente perde as estatísticas de latência agregada global (que hoje misturam células — violaria FR-004 se continuasse do jeito que está) e mantém só o que faz sentido agregado no benchmark inteiro (contagens: `sample_size`, `successful_executions`, `success_rate`).

**Rationale**: O docstring atual do endpoint (`benchmark_viewset.py:205-207`) diz explicitamente "não inclui os resultados individuais por célula/perfil; use `GET /execucoes/...` pra isso" — uma decisão deliberada de quando esse endpoint foi feito, quando não existia agregação por célula pra oferecer (só linhas cruas). Agora que a US-20a entrega estatística de verdade por célula, faz mais sentido estender esse mesmo endpoint (que já é "resultados agregados do benchmark") do que forçar o cliente a buscar execuções cruas e calcular mediana/IQR/p95 na mão. O docstring precisa ser atualizado como parte da task de implementação, já que a afirmação atual deixa de ser verdadeira.

**Alternatives considered**: Endpoint novo dedicado (ex.: `GET /benchmarks/{id}/resultados-por-celula/`) — rejeitado por simplicidade (Princípio VI): não há necessidade real de dois endpoints quando estender o existente resolve sem ambiguidade, e evita duplicar a lógica de buscar/serializar o benchmark.

## 3. Chave de agrupamento da célula

**Decision**: `(model_id, hardware_profile_id, prompt_id)` — os três FKs já existentes em `Execution`.

**Rationale**: É exatamente a definição de "célula" usada em toda a documentação do projeto desde a US-10 ("matriz modelos × perfis × prompts × N"), sem ambiguidade a resolver.

**Alternatives considered**: N/A — não havia alternativa razoável, a definição já vem do backlog/spec de outras USs.

## 4. `hardware_profile_id` nulo (perfil excluído após o fato, US-03)

**Decision**: Uma execução com `hardware_profile=None` forma sua própria célula normalmente (agrupada com outras execuções que também tenham `hardware_profile=None` para o mesmo modelo/prompt), com `hardware_profile_id: null` e `hardware_profile_name: null` (ou um rótulo como `"(perfil excluído)"`) na resposta — não é erro, não é descartada, não se mistura com células de perfil não-nulo.

**Rationale**: Consistente com a decisão já tomada na US-02/US-03 (excluir um perfil não apaga execuções que o usaram — `hardware_profile` fica `SET_NULL`). Tratar como uma célula distinta e válida evita perder dado ou lançar erro por causa de uma decisão de outra US.

**Alternatives considered**: Excluir essas execuções da agregação — rejeitado, perderia dado real sem necessidade; misturar com alguma célula de perfil não-nulo — rejeitado, não haveria critério razoável pra decidir com qual.
