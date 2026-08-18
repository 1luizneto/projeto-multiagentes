# Research: Exportar Resultados em JSON

## Decisão 1 — Formato do endpoint e do corpo da resposta

**Decision**: `GET /benchmarks/{id}/exportar-resultados/`, action de detalhe (`@action(detail=True, methods=["get"])`) em `BenchmarkViewSet`. A resposta é o documento JSON estruturado retornado **diretamente** como corpo (`Response(data)`), não uma string JSON embrulhada num campo `content` como o antigo `POST /configuracoes/exportar/` (US-09) faz.

**Rationale**: A US-19 fala em "integração programática" — quem consome esse endpoint quer o objeto estruturado pronto para uso, não uma string para re-parsear. As duas actions de leitura mais recentes do mesmo ViewSet (`resultados`, US-10; `comparar`, US-21) já seguem esse padrão de devolver o dict diretamente, então é a convenção mais nova e consistente a seguir. GET (não POST) porque é uma operação puramente de leitura, sem nenhum corpo de requisição necessário — o id já vem na URL, igual a `resultados`/`progresso`.

**Alternatives considered**: Reaproveitar o padrão de `content: <string>` do `ConfigurationViewSet.export` (US-09) — rejeitado porque obrigaria o cliente a fazer um segundo `JSON.parse`, contrariando o próprio objetivo de "integração programática" da US-19; e porque essa era a convenção mais antiga do projeto (config only), já superada pelas actions mais recentes do mesmo ViewSet.

**Nota (404)**: apesar do id vir na URL como em `resultados`/`progresso`, o corpo de erro de 404 desta action segue o padrão de `compare()` (US-21) — `{"error": "Benchmark '<uuid>' não encontrado."}`, via lookup explícito + `except DoesNotExist`, não o `self.get_object()`/corpo `{"detail": "Not found."}` padrão do DRF usado por `resultados`/`progresso`. Escolha corrigida após achado I1/I2 do `/speckit-analyze` (2026-08-18) — mantém o formato de erro consistente em toda a superfície nova de leitura do `BenchmarkViewSet` (`comparar` e `exportar-resultados`), e permite logar o caso de não encontrado (Constitution, Princípio III), que `get_object()` não expõe.

## Decisão 2 — Fonte da seção de configuração (FR-009)

**Decision**: Se `benchmark.snapshot` (FK para `BenchmarkConfiguration`) já existir, usar `benchmark.snapshot.full_config` como está — imutável, com checksum verificável. Se não existir, reconstruir ao vivo chamando `ConfigurationExporter.build_config_dict(benchmark)` (mesmo helper já usado pela US-09), **sem** persistir um snapshot novo como efeito colateral.

**Rationale**: Reaproveita a garantia de imutabilidade/checksum que já existe (US-08) quando disponível, sem forçar toda exportação de resultados a também criar um registro de config — isso tornaria uma operação de leitura em uma que também escreve, o que o usuário explicitamente rejeitou ao escolher a opção C na fase de clarify da spec.

**Alternatives considered**: Sempre gerar/persistir um snapshot novo no momento da exportação (opção A da pergunta original) — rejeitado pelo usuário por acoplar uma leitura a um efeito colateral de escrita. Sempre reconstruir ao vivo, ignorando snapshot existente (opção B) — rejeitado porque descartaria a garantia de checksum já disponível nos casos em que ela existe.

## Decisão 3 — Perfis de hardware não fazem parte do snapshot

**Decision**: A lista de perfis de hardware associados ao benchmark (`benchmark.hardware_profiles.all()`) é sempre buscada **ao vivo**, como um campo separado no documento de exportação — nunca lida do snapshot, mesmo quando um snapshot existe.

**Rationale**: Investigação do código mostrou que `ConfigurationExporter.build_config_dict` e `ConfigurationImporter` (US-09) nunca incluíram `hardware_profiles` no formato de snapshot — o conceito de "config imutável" desse model sempre foi só modelos + prompts + parâmetros de geração. Tratar hardware profiles como parte do snapshot exigiria mudar um formato já em uso (risco de quebrar snapshots antigos/checksums existentes), o que está fora do escopo desta US. Como a clarificação da spec (Q1) exige que a lista de perfis apareça no export por motivo de reprodutibilidade, a solução mais simples é buscá-la ao vivo, à parte do bloco de config vindo do snapshot — sem tocar no model `BenchmarkConfiguration` nem no formato que ele já persiste.

**Alternatives considered**: Estender `BenchmarkConfiguration.full_config` para incluir `hardware_profiles` dali em diante — rejeitado: mudaria retroativamente o "contrato" de um formato de snapshot já usado por import/export (US-09) e por benchmarks já persistidos, sem necessidade real (a US-19 só precisa que a informação apareça em algum lugar do documento exportado, não especificamente dentro do bloco de snapshot).

## Decisão 4 — Como juntar métricas de latência/recursos a cada execução

**Decision**: `OllamaMetric` e `ResourceUsageSample` são relacionados a `Execution` por um campo de texto solto (`execution_id`, não FK) — `ResultsExportService` busca ambos com `.filter(execution_id__in=[str(e.id) for e in executions])`, monta dois dicionários indexados por `execution_id` (pegando o registro mais recente por id, defensivamente, caso exista mais de um) e faz o join em memória ao montar cada entrada de resultado.

**Rationale**: Mesmo padrão de acesso já usado em `AnalyticsService.aggregate_resource_usage`/`aggregate_response_quality` (US-21) — essas duas tabelas foram desenhadas deliberadamente sem FK direta pra não acoplar `ollama_metrics` à estrutura interna de `benchmarks` (comentário already presente no model `ResourceUsageSample`). Buscar tudo de uma vez com `execution_id__in` evita N+1 queries (uma consulta por tabela, não uma por execução).

**Alternatives considered**: Uma query por execução dentro do loop de montagem — rejeitado por gerar N+1 queries desnecessárias num endpoint que pode listar centenas de execuções.

## Decisão 5 — Execuções sem métricas ainda coletadas

**Decision**: Quando não existe `OllamaMetric`/`ResourceUsageSample` correspondente a uma execução (`FAILED`, `SKIPPED`, `TIMEOUT`, `PENDING`, ou uma corrida real que falhou antes de chamar `registrar_repeticao`), os blocos `latency_metrics`/`resource_metrics` daquela entrada aparecem como `null` no JSON — nunca como um objeto com campos zerados.

**Rationale**: Requisito explícito da spec (FR-008) — dado ausente nunca pode ser confundido com medição real de valor zero. Mesmo princípio já aplicado na US-21 (`aggregate_resource_usage`/`aggregate_response_quality` retornam `available: False` em vez de zeros).

**Alternatives considered**: Omitir a entrada de resultado inteira quando não há métricas — rejeitado, contraria FR-003/SC-002 (toda execução persistida deve aparecer, incluindo as que falharam, com seu status real).

## Decisão 6 — Onde a lógica vive

**Decision**: Serviço novo `ResultsExportService` em `benchmarks/services/results_export_service.py`, com um método principal `build_export_dict(benchmark) -> dict`. A view (`@action` em `BenchmarkViewSet`) só busca o benchmark por pk (já resolvido pelo `get_object()` padrão do DRF) e delega a montagem inteira ao serviço.

**Rationale**: Mesmo padrão de "um serviço por responsabilidade" já estabelecido no app (`ConfigurationExporter`, `BenchmarkComparisonService`, `AnalyticsService`) — mantém a view fina e a lógica de montagem testável isoladamente sem precisar de request/response do DRF.

**Alternatives considered**: Colocar a lógica direto em `BenchmarkExecutor` (que já tem `generate_results`) — rejeitado porque `BenchmarkExecutor` já é uma classe grande focada em orquestração de execução; exportação de resultados é uma responsabilidade de leitura/relatório, mais alinhada ao papel dos serviços de "exporter"/"comparison" já existentes.
