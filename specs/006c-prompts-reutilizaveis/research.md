# Phase 0 Research: Prompts Reutilizáveis (Biblioteca com Cópia por Benchmark)

## Decisão 1 — Reaproveitar `TextPrompt`/`MultimodalPrompt` em vez de criar models novos

**Decision**: Tornar `TextPrompt.benchmark_config` **nullable** (`null=True, blank=True`). Uma linha com `benchmark_config=None` é um **prompt da biblioteca** (livre, editável, excluível); uma linha com `benchmark_config` preenchido é a **cópia** de um benchmark (mesmo comportamento de hoje — nunca editada via API). Nenhum model novo (`PromptTemplate` ou similar) é criado.

**Rationale**: A distinção "biblioteca vs. cópia" é só sobre *onde o registro está pendurado* (tem benchmark ou não), não sobre uma estrutura de dados diferente — os dois têm exatamente os mesmos campos (`label`, `text`, `expected_response`, e os campos multimodais quando aplicável). Introduzir um model paralelo duplicaria `MultimodalPrompt`'s herança multi-tabela (`image_base64`/`image_format`/`image_size`/`can_be_skipped`/`skip_reason`) sem necessidade real (Constitution, Princípio VI — YAGNI). Reaproveitar o model existente também torna a migração de dados trivial (nenhuma linha precisa mudar de tabela).

**Alternatives considered**: Model novo `PromptTemplate` (+ `MultimodalPromptTemplate` espelhando a herança) com uma FK `benchmark_config` continuando obrigatória em `TextPrompt` — rejeitado por duplicar toda a estrutura de campos e validação (imagem, dimensões, formato) só para representar "o mesmo dado, sem dono".

## Decisão 2 — Rastreabilidade via FK auto-referente opcional

**Decision**: Novo campo `TextPrompt.source_prompt = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='copies')`. Ao copiar um prompt da biblioteca para um benchmark, a cópia recebe `source_prompt=<prompt da biblioteca escolhido>`. Excluir o prompt de origem não é bloqueado — `source_prompt` da cópia simplesmente vira `None` (comportamento nativo de `SET_NULL`).

**Rationale**: Resolve a Clarification (2026-08-17, pergunta 2) sem lógica customizada — `on_delete=SET_NULL` já entrega exatamente "referência informativa, não vinculante" de graça. Definido uma única vez em `TextPrompt`, herdado automaticamente por `MultimodalPrompt` (herança multi-tabela).

**Alternatives considered**: Guardar só um `source_prompt_id` como `UUIDField` solto (sem FK de verdade) — rejeitado: perderia a garantia automática de "ficar nulo quando o original é excluído" (teria que ser feito manualmente em algum signal/serviço), sem ganho real.

## Decisão 3 — Unicidade de rótulo: nenhuma mudança de schema necessária

**Decision**: O `unique_together = ['label', 'benchmark_config']` já existente continua exatamente como está. Como `benchmark_config` passa a aceitar `NULL`, e bancos SQL (incluindo SQLite, usado em dev) tratam `NULL` como **distinto** em índices únicos, múltiplas linhas com `benchmark_config=NULL` e o mesmo `label` já são permitidas automaticamente pela própria constraint existente — sem precisar de nenhuma condição especial.

**Rationale**: Resolve FR-013 (rótulo único só entre cópias do mesmo benchmark; livre na biblioteca) sem escrever nenhuma validação nova — é uma consequência direta da semântica padrão de `UNIQUE` com `NULL` em SQL. Confirmado o mesmo comportamento vale pra Postgres (caso o projeto migre de banco no futuro).

**Alternatives considered**: `unique_together` explícito só entre cópias (`Meta.constraints` com `condition=Q(benchmark_config__isnull=False)`) — funcionalmente equivalente, mas desnecessário dado que o comportamento padrão já entrega o resultado certo; adicionar a condição explícita seria complexidade sem ganho (YAGNI).

## Decisão 4 — Migração de dados: backfill 1-para-1, sem deduplicação

**Decision**: Uma migration de dados (`RunPython`) que, para cada `TextPrompt`/`MultimodalPrompt` já existente (todos com `benchmark_config` preenchido hoje), cria uma **nova** linha equivalente na biblioteca (`benchmark_config=None`, mesmo `label`/`text`/`expected_response`/campos multimodais) e seta `source_prompt` da linha original apontando pra essa nova linha da biblioteca.

**Rationale**: Atende FR-012/SC-004 (prompts existentes passam a estar na biblioteca) da forma mais previsível e segura — 1 cópia existente → exatamente 1 entrada nova na biblioteca, sem tentar adivinhar quais prompts "são o mesmo" entre benchmarks diferentes por similaridade de conteúdo (isso exigiria heurística de comparação, risco de juntar prompts que só parecem iguais). Simples de reverter (a migration reversa só apaga as linhas criadas com `benchmark_config IS NULL` que tiverem `copies` apontando pra elas).

**Alternatives considered**: Deduplicar por `(label, text, expected_response)` idênticos entre benchmarks diferentes, criando só 1 entrada de biblioteca compartilhada — rejeitado: adiciona complexidade e um risco real de falso-positivo (dois prompts com texto idêntico por coincidência, mas semanticamente não relacionados, ficariam artificialmente "linkados" na origem) sem nenhum requisito pedindo isso.

## Decisão 5 — Endpoint novo para a biblioteca

**Decision**: Novo `PromptViewSet` (`GET/POST /api/v1/benchmarks/prompts/`, `GET/PATCH/DELETE /api/v1/benchmarks/prompts/{id}/`), com `queryset = TextPrompt.objects.filter(benchmark_config__isnull=True)`. CRUD completo, sem nenhuma trava — é exatamente o endpoint que a tela de gerência de prompts do frontend consome.

**Rationale**: Segue o padrão já estabelecido de um `ViewSet` por recurso no app `benchmarks` (`BenchmarkViewSet`, `SlmModelViewSet`, `ExecutionViewSet`, `ConfigurationViewSet`). Como o `queryset` já filtra por `benchmark_config__isnull=True`, o endpoint nunca expõe nem permite editar uma cópia pertencente a um benchmark — a proteção da User Story 3 (cópias nunca são afetadas) é garantida estruturalmente pelo próprio filtro, não por uma checagem condicional de "está em uso?".

**Alternatives considered**: Reaproveitar `BenchmarkViewSet` com uma sub-rota (`/benchmarks/{id}/prompts/`) — rejeitado: a biblioteca é global, não pertence a nenhum benchmark específico; um recurso de primeiro nível (`/prompts/`) é mais direto e é exatamente como a User Story 1/3/4 descrevem a capacidade (gerenciar e consultar a biblioteca, não "os prompts de um benchmark").

## Decisão 6 — Como um benchmark passa a "escolher" prompts da biblioteca

**Decision**: `PromptSerializer` (usado dentro de `BenchmarkSerializer.create()`) passa a aceitar um campo opcional `id`. Quando presente, o sistema busca o prompt da biblioteca com aquele id e cria uma cópia pra o benchmark (`TextPrompt.clone_for_benchmark(benchmark)`, novo método de instância). Quando ausente, o comportamento atual continua (cria um prompt novo com o conteúdo enviado) — mas agora esse prompt novo nasce **na biblioteca** primeiro (`benchmark_config=None`) e imediatamente ganha uma cópia pro benchmark, unificando os dois caminhos no mesmo mecanismo (FR-008/Assumption).

**Rationale**: Muda o mínimo possível do contrato de API existente (`prompts` continua uma lista de objetos no `BenchmarkSerializer`) — só adiciona um campo opcional (`id`) pra habilitar reuso, sem quebrar clientes que hoje sempre mandam conteúdo completo. O método `clone_for_benchmark` fica no próprio model (`TextPrompt`), já que precisa lidar com o `hasattr(self, "multimodalprompt")` do mesmo jeito que `PromptSerializer.to_representation`/`configuration_exporter.py` já fazem hoje — reaproveita o padrão existente em vez de inventar um novo.

**Alternatives considered**: Endpoint dedicado `POST /benchmarks/{id}/prompts/{prompt_id}/associar/` separado da criação do benchmark — rejeitado por YAGNI: a spec não pede associar prompt a um benchmark já existente (FR-004 é no momento da criação), só cobrir isso deixaria o fluxo mais simples sem essa rota extra.

## Decisão 7 — `ConfigurationImporter` segue a mesma regra

**Decision**: `ConfigurationImporter._process_import` passa a criar cada prompt do manifesto importado como entrada de biblioteca primeiro, depois clonar pro benchmark importado — mesmo mecanismo da Decisão 6, sem tratamento especial pra importação.

**Rationale**: Consistência — um manifesto importado "cria prompts durante a criação de um benchmark", exatamente o cenário do FR-008. Não replicar a regra ali deixaria os prompts vindos de import permanentemente fora da biblioteca, uma inconsistência sem justificativa.

## Decisão 8 — Proteção contra edição de cópia fica no nível do endpoint, não do model

**Decision**: Nenhuma trava nova é adicionada em `TextPrompt.save()`/`clean()` impedindo edição de uma cópia (`benchmark_config` preenchido). A proteção (User Story 3) é estrutural: `PromptViewSet` (o único lugar com `update`/`destroy` de prompt) só enxerga `benchmark_config__isnull=True`; não existe, nem existia antes desta mudança, nenhum endpoint que edite uma cópia.

**Rationale**: Simplicidade (Constitution, Princípio VI) — adicionar uma trava no model seria defesa redundante para um caminho de código que não existe hoje nem é criado por esta US. Se um consumidor futuro precisar editar cópias por algum motivo novo, essa decisão pode ser revisitada nesse momento, com um caso de uso real guiando o desenho.

## Resumo das dependências (sem nada novo)

| Dependência | Já existe? | Uso nesta US |
|---|---|---|
| `TextPrompt`/`MultimodalPrompt` (herança multi-tabela) | Sim | Reaproveitado como base de biblioteca + cópia |
| `unique_together=['label','benchmark_config']` | Sim | Reaproveitado sem alteração — semântica de `NULL` já resolve FR-013 |
| Padrão `hasattr(instance, "multimodalprompt")` | Sim (`PromptSerializer`, `configuration_exporter.py`) | Reaproveitado em `clone_for_benchmark` |
| Django REST Framework `ModelViewSet` | Sim (`BenchmarkViewSet` etc.) | Novo `PromptViewSet` segue o mesmo padrão |

Nenhuma dependência nova de terceiros. Uma migration de schema (`0008`, nullable + FK nova) e uma migration de dados (backfill).
