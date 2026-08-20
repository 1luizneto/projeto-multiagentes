# Research: Avaliar Qualidade das Respostas

## Decisão 1 — Chamar a API REST do Gemini via `httpx`, sem SDK oficial

**Decision**: `GeminiJudgeClient` chama diretamente `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}` via `httpx.Client` (mesma biblioteca já usada no projeto), com um corpo simples (`contents` com um único prompt de texto) e `generationConfig.responseMimeType: "application/json"` (o Gemini suporta forçar saída JSON estruturada, evitando parsing frágil de texto livre).

**Rationale**: `httpx` já é dependência do projeto (client Ollama, tratamento de `httpx.TimeoutException` em `benchmark_executor.py`) — reaproveitar evita adicionar a SDK oficial do Google (`google-generativeai`/`google-genai`) só para uma única chamada REST simples, indo contra o Princípio VI (Simplicidade). `responseMimeType: "application/json"` reduz drasticamente o risco de resposta mal-formada em comparação a pedir "responda em JSON" só via instrução de texto.

**Alternatives considered**: SDK oficial do Google — rejeitada por trazer uma dependência nova pesada (e sua própria árvore de transitive deps) para cobrir uma única chamada HTTP que `httpx` já resolve.

## Decisão 2 — Formato da nota e do prompt do juiz

**Decision**: O juiz retorna um JSON com dois campos: `score` (float 0.0–1.0, onde 1.0 = resposta corresponde completamente ao gabarito em conteúdo, mesmo com palavras diferentes; 0.0 = não corresponde) e `rationale` (string curta explicando a nota). O prompt enviado ao Gemini inclui: o texto do prompt original (contexto), o gabarito (`expected_response`) e a resposta gerada pelo modelo avaliado — pedindo explicitamente para julgar correção/utilidade do conteúdo, não formatação/estilo.

**Rationale**: Uma escala contínua 0.0–1.0 é simples de agregar (média, comparação `favorable` em US-21, mesmo padrão de `_favorable(a, b, higher_is_better=True)` já usado em `BenchmarkComparisonService`) e simples de exportar (US-19). `rationale` dá auditabilidade (por que essa nota) sem exigir uma taxonomia rígida de "categorias de veredito" que a spec deliberadamente deixou como decisão de implementação (spec.md, Assumptions).

**Alternatives considered**: Veredito categórico fixo (CORRETO/PARCIAL/INCORRETO) sem nota numérica — rejeitado por perder granularidade útil pra comparação (US-21) e não ser trivialmente agregável/comparável como um float.

## Decisão 3 — Modelo do `ResponseEvaluation` e resolução de "avaliação corrente"

**Decision**: Novo model `ResponseEvaluation` em `benchmarks/models/response_evaluation.py`: FK para `Execution` (`on_delete=models.CASCADE`, `related_name="evaluations"`), `score` (FloatField), `rationale` (TextField), `judge_model` (CharField, ex: `"gemini-2.5-flash"`), `raw_response` (JSONField, resposta crua pra auditoria/depuração), `evaluated_at` (DateTimeField `auto_now_add=True`). Sem `unique_together` — múltiplas linhas por execução são o histórico (FR-008). Um método de manager/queryset `ResponseEvaluation.objects.latest_per_execution(execution_ids)` resolve a "avaliação corrente" (a mais recente por `execution_id`, usando `evaluated_at` como critério de desempate), reaproveitado por US1 (consulta), US-19 e US-21.

**Rationale**: FK real (não `execution_id` como string solta, ao contrário do padrão usado por `ollama_metrics.OllamaMetric`/`ResourceUsageSample`) porque `ResponseEvaluation` vive no mesmo app que `Execution` — não há a mesma razão de desacoplamento entre apps que motivou o padrão de string em `ollama_metrics` (comentário já presente no código: evita acoplar `ollama_metrics` à estrutura interna de `benchmarks`). Aqui os dois já são o mesmo app, então FK real com `related_name` é mais simples e mais idiomático Django (permite `execution.evaluations.all()` diretamente).

**Alternatives considered**: Campo `is_current`/`is_latest` booleano mantido por escrita (marcar a anterior como `False` ao inserir uma nova) — rejeitado por adicionar um estado mutável redundante (a mesma informação já é derivável de `evaluated_at`), risco de inconsistência se uma escrita falhar no meio, e vai contra o padrão de Value Object imutável já usado em `BenchmarkConfiguration` (nunca UPDATE, só INSERT).

## Decisão 4 — Elegibilidade, padrão skip vs. reavaliação forçada (FR-002/FR-012)

**Decision**: `QualityJudgeService.evaluate_benchmark(benchmark, force=False)` monta a lista de execuções do benchmark (`benchmark.executions.select_related("prompt").all()`), classifica cada uma em: `sem_gabarito` (prompt sem `expected_response`), `nao_concluida` (status != COMPLETED), `ja_avaliada` (tem `ResponseEvaluation` E `force=False`) ou `elegivel` (o resto). Só as `elegivel` disparam chamada ao juiz; as demais entram no resumo de retorno com o motivo, sem chamada nenhuma.

**Rationale**: Implementação direta de FR-002/FR-003/FR-004/FR-012 — a classificação em 4 categorias mutuamente exclusivas garante SC-002 ("nenhuma execução fica ambígua") por construção: toda execução do benchmark cai em exatamente uma categoria no resultado.

**Alternatives considered**: Filtrar direto no banco (`.exclude(...)`) sem contar/reportar as excluídas — rejeitado porque a spec exige que as execuções não-avaliadas apareçam marcadas com o motivo (FR-003/FR-004/SC-002), não apenas fiquem de fora silenciosamente.

## Decisão 5 — Isolamento de falha por execução (FR-006)

**Decision**: `QualityJudgeService` chama `GeminiJudgeClient.judge(...)` dentro de um `try/except` por execução — uma exceção (timeout, erro HTTP, JSON malformado na resposta do Gemini) vira uma entrada em `falhas` no resultado (execution_id + mensagem), e o loop continua para a próxima execução elegível. Nenhuma exceção de uma chamada individual propaga e aborta a solicitação inteira.

**Rationale**: Mesmo padrão de resiliência já usado em `benchmark_executor.py` (uma célula falhando não aborta o benchmark inteiro) — consistente com o estilo do projeto de nunca deixar uma falha pontual derrubar um processo em lote.

**Alternatives considered**: Abortar a solicitação inteira no primeiro erro — rejeitado explicitamente pela spec (FR-006).

## Decisão 6 — Descontinuar `aggregate_response_quality`, manter `analyze_response_quality`

**Decision**: `AnalyticsService.aggregate_response_quality` (o agregador simplificado criado na US-21 especificamente para alimentar `_compare_quality`) é removido — vira código morto assim que `_compare_quality` passa a usar `ResponseEvaluation.objects.latest_per_execution(...)` (FR-010/FR-011). `AnalyticsService.analyze_response_quality` (usado por `benchmark_executor.py` para popular `Execution.metrics` a cada execução) **não é tocado** — continua rodando exatamente como hoje, só que seu resultado deixa de ser lido por qualquer coisa relacionada a "qualidade reportada" (US-19/US-21).

**Rationale**: `aggregate_response_quality` fica sem nenhum chamador depois desta US — mantê-lo seria código morto paralelo ao novo mecanismo, contra o Princípio VI. Já `analyze_response_quality`/`Execution.metrics` seguem sendo escritos pelo caminho de execução cronometrada (`benchmark_executor.py`) — removê-los exigiria tocar código sensível ao RNF-01 sem nenhum requisito funcional exigindo isso (plan.md, Assumptions); a limpeza completa fica pra uma oportunidade futura, não esta US.

**Alternatives considered**: Remover `analyze_response_quality`/`Execution.metrics` também, já que "sua função original" não é mais consumida — rejeitado por expandir o escopo desta US para dentro de `benchmark_executor.py` sem necessidade, aumentando o risco de tocar o caminho crítico de execução (RNF-01) por uma limpeza cosmética.

## Decisão 7 — Endpoints

**Decision**: Duas actions novas em `BenchmarkViewSet`, mesmo padrão de `compare()`/`export_results()`:
- `POST /benchmarks/{id}/avaliar/` — corpo opcional `{"forcar_reavaliacao": bool}` (default `false`). Dispara a avaliação (US1), retorna o resumo completo (avaliadas agora, já avaliadas antes/mantidas, sem gabarito, não concluídas, falhas).
- `GET /benchmarks/{id}/avaliacoes/` — sem corpo. Retorna o estado persistido atual (avaliação corrente por execução + mesma categorização de motivo) sem nenhuma chamada ao juiz (US2).

**Rationale**: Separar disparo (`POST`, tem efeito colateral/custo) de consulta (`GET`, idempotente, sem custo) é a modelagem REST mais direta para FR-001 vs. US2 — evita qualquer ambiguidade sobre se uma chamada `GET` poderia acidentalmente disparar uma chamada cara ao Gemini.

**Alternatives considered**: Um único endpoint com um parâmetro `dry_run`/`apenas_consultar` — rejeitado por tornar mais fácil o erro operacional de disparar uma avaliação cara sem querer (esquecer o parâmetro), contra o espírito de "ação explícita" da RNF-06/FR-009.

## Decisão 8 — Configuração da chave e do modelo

**Decision**: `config/settings.py` ganha `GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")` (sem default — `None` quando ausente) e `GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")`. `QualityJudgeService`/a view verificam `settings.GEMINI_API_KEY` antes de qualquer chamada — se `None`/vazio, recusa com uma mensagem clara (FR-005), sem tentar a chamada.

**Atualização (2026-08-18, validação manual com chave real)**: o default original desta decisão (`gemini-2.5-flash`) foi testado numa chave nova e retornou 404 — "This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.6-flash...". Trocado o default pra `gemini-3.6-flash`, confirmado funcional (`generateContent` 200 OK) na mesma validação. Reforça por que o modelo é configurável via env var (research.md original) em vez de hardcoded sem fallback: a API do Gemini descontinua modelos com o tempo, e o projeto precisa sobreviver a isso sem exigir alteração de código — só do valor de `GEMINI_MODEL`.

**Rationale**: Mesmo padrão `os.environ.get` já usado para `SECRET_KEY`/`DJANGO_DB_PATH`/etc. em `config/settings.py` — nenhuma convenção nova introduzida. Modelo configurável (não hardcoded) permite trocar de versão do Gemini sem alterar código.

**Alternatives considered**: Guardar a chave no banco (ex: campo num model de configuração) — rejeitado por adicionar superfície de gerenciamento (tela/endpoint pra CRUD de chave) explicitamente fora de escopo desta US (spec.md, Assumptions).
