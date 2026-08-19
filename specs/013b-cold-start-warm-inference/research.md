# Phase 0 Research: Separar Cold Start de Warm Inference

Nenhum `NEEDS CLARIFICATION` restou no Technical Context do plan.md — todas as decisões abaixo partem de investigação direta do código já existente (`Backend/benchmarks/services/benchmark_executor.py`, `ollama_service.py`, `analytics_service.py`) e da API instalada do client `ollama` (0.6.2), não de trade-offs em aberto.

## Decisão 1: Como detectar cold start — rastreamento determinístico no executor, não parsing de `load_duration_ns`

**Decision**: A classificação cold/warm é feita inteiramente pelo `BenchmarkExecutor`, via uma variável local `current_loaded_model` dentro de `_run_profile_cells`, resetada a `None` toda vez que o container restrito do perfil é (re)criado. Antes de despachar uma task: `is_cold = task["model_name"] != current_loaded_model`.

**Rationale**: O executor já controla, de forma determinística, a ordem em que as tasks de um perfil são processadas (`_build_task_payload`/`prepare_executions` já agrupam todas as repetições do mesmo modelo antes de trocar para o próximo — ver spec.md, Assumptions) e já sabe exatamente quando o container foi recriado (mesmo `while remaining:` que hoje trata o restart por OOM/timeout, US-12). Não há necessidade de inferir "o modelo estava residente?" a partir da resposta da API — o executor já sabe a resposta com certeza, porque é ele quem decide a sequência de chamadas.

**Alternatives considered**:
- **Inferir via `load_duration_ns` da resposta do Ollama** (campo já coletado por `OllamaMetric`, US-14): rejeitado como sinal *primário* — é uma métrica de tempo (sujeita a variação/threshold arbitrário para decidir "isso conta como cold?"), acopla a classificação a um detalhe de implementação do runtime Ollama, e é mais difícis de testar de forma determinística com mocks (um mock de resposta precisaria simular `load_duration_ns` realista em vez de simplesmente não retornar erro). O rastreamento no executor já resolve o requisito sem essa dependência.

## Decisão 2: Gerenciamento de `keep_alive` — explícito em toda chamada, descarregamento explícito na troca de modelo

**Decision**: Toda chamada de inferência despachada por `_run_profile_cells` (cold ou warm) passa `keep_alive=-1` (residência indefinida, controlada só pelo próprio executor) para `OllamaService.generate_response`/`multimodal_chat`. Ao detectar troca de modelo dentro do mesmo container (`is_cold` e `current_loaded_model is not None`), o executor chama `OllamaService.unload_model(current_loaded_model)` — que despacha `client.generate(model=..., keep_alive=0)` sem prompt, mecanismo documentado do Ollama para descarregar um modelo da memória sem rodar inferência — **antes** de despachar a primeira task do novo modelo.

**Rationale**: Resolve FR-004 (residência garantida entre repetições, independente do intervalo real entre chamadas) e FR-004a/Clarifications Q2 (evita os dois modelos ficarem residentes ao mesmo tempo durante a troca, risco real de OOM evitável em perfis como `2cpu-2gb`). `client.generate`/`client.chat` já suportam `keep_alive: float | str | None` nativamente na versão instalada (`ollama==0.6.2`, confirmado via introspecção de assinatura) — nenhuma dependência nova.

**Alternatives considered**:
- **Confiar no timeout padrão (5 min) do Ollama**: rejeitado — não satisfaz "gerenciar explicitamente" (FR-004), e não resolve a troca de modelo (o Ollama não garante descarregar o modelo anterior antes de carregar o novo só porque o timeout implícito eventualmente expiraria).
- **Descarregar o modelo anterior chamando o mesmo `generate_response` usado para inferência real, só com prompt vazio**: rejeitado em favor de um método dedicado (`unload_model`) — mais explícito na leitura do código, evita reaproveitar o caminho de métricas/retry pensado para inferência real numa chamada que não é uma inferência.
- **Fazer o descarregamento explícito ser bloqueante/crítico (falha da célula se o unload falhar)**: rejeitado — descarregar é housekeeping best-effort; se falhar (ex.: modelo já foi despejado por outro motivo), a chamada seguinte de inferência ainda funciona normalmente (o Ollama carrega o modelo pedido de qualquer forma). Falha aqui vira `logger.warning`, não interrompe o processamento da célula seguinte.

## Decisão 3: Modelo de dados — `is_cold_start` como `BooleanField` nullable em `Execution`, não um novo valor de `status`

**Decision**: `Execution.is_cold_start = models.BooleanField(null=True, blank=True)`. `True` = cold start, `False` = warm inference, `None` = não se aplica (qualquer status que não seja `COMPLETED` — `FAILED`, `TIMEOUT`, `SKIPPED`, `CANCELLED`, `PENDING`, `RUNNING`).

**Rationale**: `ExecutionStatus` (US-12) já representa o resultado/lifecycle da execução; cold/warm é uma dimensão ortogonal que só faz sentido para execuções que de fato completaram uma inferência. Um campo nullable separado evita multiplicar `ExecutionStatus` (ex.: `COMPLETED_COLD`/`COMPLETED_WARM`), o que quebraria todo filtro existente por `status=ExecutionStatus.COMPLETED` (usado em `AnalyticsService`, `get_progress`, testes já existentes).

**Alternatives considered**:
- **Novos valores de `ExecutionStatus`**: rejeitado pelo motivo acima — regressão desnecessária em código já estável (US-12).
- **Guardar a informação dentro do `metrics` JSONField** (como já é feito para o motivo de skip multimodal, `{"skipped": True}`): rejeitado — cold/warm é um dado estruturado de primeira classe, consultado/filtrado com frequência (US2/US4 do spec) e usado como critério de agregação estatística (FR-006); um campo de coluna própria permite filtro/índice direto via ORM, o que um valor dentro de um JSONField não oferece de forma eficiente.

## Decisão 4: `AnalyticsService.calculate_statistics` — filtrar por `is_cold_start=False` só na amostra de latência/throughput

**Decision**: `successful_runs` (hoje filtrado só por `status=="COMPLETED"`) continua alimentando `sample_size`/`successful_executions`/`success_rate` sem alteração. Uma nova subamostra `warm_runs` (`successful_runs` filtrado adicionalmente por `is_cold_start is False`) alimenta exclusivamente `times`/`tps_list`, logo `latency_seconds`/`throughput_tps`. O retorno ganha `cold_start_count` (quantas execuções warm foram excluídas por serem cold start), `warm_sample_size` (`len(warm_runs)`), e `has_sufficient_warm_samples` (`warm_sample_size > 0`) — quando `False`, `latency_seconds`/`throughput_tps` continuam presentes na resposta (não quebra o formato) mas com um sinalizador explícito em vez de um zero disfarçado de estatística real (FR-008).

**Rationale**: `calculate_statistics` já é chamado tanto com a lista completa de execuções do benchmark (`generate_results`) quanto pode ser chamado com uma lista já filtrada por célula (mesmo padrão de teste hoje usado para `test_get_progress_reflects_matrix_with_profiles`, filtrando `Execution.objects.filter(...)` antes de passar pra frente) — não é necessário construir uma agregação "por célula" nova dentro do `AnalyticsService` para esta US (isso é escopo do US-20, "Agregar repetições estatisticamente", Sprint 4); esta US só precisa garantir que, seja qual for a lista de execuções passada, cold start nunca entra na amostra de latência.

**Alternatives considered**:
- **Excluir cold start também de `success_rate`**: rejeitado — sucesso/falha é uma dimensão independente de cold/warm; uma célula cuja única execução foi um cold start bem-sucedido continua sendo, factualmente, 100% de sucesso (não há razão de negócio para escondê-la da taxa de sucesso).
- **Construir agregação por célula dentro desta US**: rejeitado por escopo — já documentado como Assumption no spec.md ("Consumidores das estatísticas principais"); antecipar isso agora duplicaria trabalho quando US-20 chegar.

## Decisão 5: Corrigir a regressão pré-existente em `BenchmarkConfig.timeout_seconds` sem migration nova

**Decision**: Mover a declaração do campo de dentro do método `clean()` (onde hoje é um bug — `models.PositiveIntegerField(...)` é instanciado como variável local, nunca vira atributo real do model) para o nível de classe de `BenchmarkConfig`, usando exatamente a mesma definição (`PositiveIntegerField`, `default=120`, mesmo `help_text`) já registrada pela migration `0006_benchmarkconfig_timeout_seconds.py`. Rodar `makemigrations benchmarks --check` depois da correção para confirmar que nenhuma migration nova é necessária (o grafo de migrations do Django já tem esse campo registrado desde a 0006 — só o `models.py` estava desalinhado).

**Rationale**: Confirmado empiricamente (`hasattr(BenchmarkConfig, 'timeout_seconds')` retorna `False` no `main` atual, e `pytest tests/benchmarks/test_executor.py` falha com `AttributeError: 'BenchmarkConfig' object has no attribute 'timeout_seconds'` em 1 teste + erro de setup em outros 21). Isso bloqueia qualquer execução real de benchmark (`exec_obj.benchmark.timeout_seconds` em `_build_task_payload`, `tasks[0]["timeout_seconds"]` em `_run_profile_cells`) e, por consequência, bloqueia testar esta própria US de ponta a ponta. Por decisão do usuário (sessão de planejamento, 2026-08-11), a correção entra no escopo de implementação desta feature.

**Alternatives considered**:
- **Reverter o merge que introduziu o bug**: rejeitado — o PR já trouxe outras mudanças válidas e já mergeadas (timeout configurável por benchmark, US-16/US-17), reverter destruiria trabalho correto junto com o bug.
- **Criar uma nova migration `AlterField`**: desnecessário — o schema do banco já está correto (a coluna existe, com o `default` certo); o problema é exclusivamente a declaração ausente no `models.py`, não o estado do banco.
