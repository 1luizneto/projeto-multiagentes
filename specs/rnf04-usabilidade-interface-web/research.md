# Phase 0 Research: Usabilidade da Interface Web (RNF-04)

## Decisão 1 — Fonte dos dados reais de hardware/latência: `exportar-resultados/`, não `ollama_metrics` cru

**Contexto**: durante a conversa que originou esta spec, a hipótese de trabalho era que seria preciso registrar rotas HTTP novas para `OllamaMetricViewSet`/`ResourceUsageSampleViewSet` (`Backend/ollama_metrics/`), hoje sem nenhum `urls.py` nem inclusão em `config/urls.py`.

**Decisão**: não expor esses ViewSets. Em vez disso, `/resultados/[id]` consome `GET /benchmarks/{id}/exportar-resultados/` (US-19, `ResultsExportService`), que **já retorna, por execução, os blocos `latency_metrics` (tokens_per_second, ttft_ms) e `resource_metrics` (peak_ram_mb, avg_cpu_percent, avg/min_cpu_freq_mhz, avg/max_temperature_celsius, throttling_suspected/reason) unidos por `execution_id`, além de `quality_evaluation`** — tudo com uma técnica de query já sem N+1 (`results_export_service.py`, `_build_results_section`), já coberta por `test_results_export_service.py`.

**Rationale**: é o dado certo, já testado, já com o *join* que o frontend precisaria refazer manualmente se consumisse `execucoes/` + `ollama-metrics/` + `resource-usage/` separados. Expor os ViewSets crus resolveria o mesmo problema com mais trabalho (registrar rotas, decidir paginação/filtros, evitar N+1 no cliente) e reintroduziria risco: `ResourceUsageSampleSerializer.Meta.fields` (`Backend/ollama_metrics/serializer.py`) tem hoje uma vírgula faltando entre `"created_at"` e `"avg_cpu_freq_mhz"` — os dois literais de string colam (`"created_atavg_cpu_freq_mhz"`), um nome de campo que não existe no model. Isso nunca quebrou nada porque o ViewSet nunca foi exercitado via HTTP (nem por teste, nem por rota registrada) — é exatamente o tipo de bug que só apareceria se essa rota fosse aberta agora. Não expor essa rota nesta feature evita acordar esse bug sem necessidade (Princípio VI, YAGNI) — se um dia for preciso consultar métricas cruas fora do contexto de um benchmark específico, essa correção vira pré-requisito daquela feature, não desta.

**Alternativas consideradas**:
- Registrar `ollama_metrics/urls.py` + corrigir o bug do serializer agora — rejeitada: nenhum FR desta spec pede consulta a métricas fora do contexto "resultados de um benchmark"; `exportar-resultados/` já cobre 100% do que as user stories pedem.
- Estender `ExecutionSerializer` (`benchmarks/serializers/execution_serializer.py`, usado por `GET .../execucoes/`) para embutir os mesmos blocos — rejeitada: duplicaria a lógica de *join* que `ResultsExportService` já implementa e testa; `exportar-resultados/` já é o endpoint "fonte da verdade" desenhado exatamente pra isso (US-19).

## Decisão 2 — Lista de benchmarks finalizados: filtro client-side sobre `GET /benchmarks/benchmarks/`

**Decisão**: `/resultados` (lista) busca `GET /benchmarks/benchmarks/` (endpoint já consumido hoje) e filtra no cliente por `status === "COMPLETED"` (`BenchmarkStatus.COMPLETED`, `benchmarks/models/benchmark_config.py`).

**Rationale**: `BenchmarkViewSet` não tem `get_queryset` com suporte a filtro por `status` via query param nem `filter_backends` configurado — adicionar isso seria mudança de contrato de um endpoint já estável, fora do escopo desta feature (nenhum FR pede filtro server-side). O padrão já usado no frontend hoje (filtros de modelo/perfil/prompt em `resultados/page.tsx`, todos client-side sobre listas já carregadas) é o mesmo aplicado aqui — consistência com o que já existe, sem mudar o backend.

**Alternativas consideradas**:
- Adicionar `?status=` filtrável no backend — rejeitada por YAGNI: a lista de benchmarks é tipicamente pequena (escala de um projeto de pesquisa, não milhares de registros), filtro client-side é suficiente e não exige tocar em `Backend/`.

## Decisão 3 — Matriz comparativa (US-20c) vive em `/resultados/[id]`, não em `/comparar`

**Contexto**: a primeira leitura da conversa presumiu que `matriz-comparativa/` seria parte da tela de comparação entre benchmarks. Não é — `comparative_matrix` é `@action(detail=True, ...)` em `BenchmarkViewSet`: opera sobre **um único** `benchmark_id`, cruzando modelo × perfil de hardware testados *dentro* daquele benchmark (`specs/020c-matriz-comparativa-pareto/contracts/matriz-comparativa.md`).

**Decisão**: `/resultados/[id]` consome `matriz-comparativa/` (junto com `exportar-resultados/`) — é dado daquele benchmark. `/comparar` consome exclusivamente `comparar` (US-21, `@action(detail=False, ...)`, query params `benchmark_a`/`benchmark_b`), que é a única ação de fato cross-benchmark, e sempre entre exatamente dois.

**Rationale**: alinhar a tela à granularidade real do dado evita uma tela "Comparar" que precisaria decidir arbitrariamente entre dois modos de operação (um benchmark cruzando modelo×perfil vs. dois benchmarks cruzando tudo) — cada endpoint já define sua própria granularidade, a UI só segue.

## Decisão 4 — Sem suíte de teste automatizada para o frontend nesta feature

**Decisão**: a validação desta feature é manual, guiada por `quickstart.md`, uma seção por user story — mesmo padrão já usado nas telas existentes do projeto (nenhuma delas tem teste automatizado hoje: sem Jest/Vitest/Playwright configurado em `Frontend/package.json`).

**Rationale**: a constituição (Stack & Technology Constraints) só torna pytest/pytest-django obrigatório para o backend; não introduzir uma ferramenta de teste de frontend nova só para esta feature seria escopo além do pedido (Princípio VI). Se o time decidir estabelecer testes de frontend, é uma decisão de projeto maior que esta RNF, não algo pra decidir de passagem aqui.

**Alternativas consideradas**: introduzir Vitest + Testing Library agora — rejeitada por escopo (nenhum FR desta spec pede isso; seria uma mudança de ferramental do projeto, não desta feature).
