# Phase 0 Research: Tratar Falhas Durante a Execução

Nenhum `[NEEDS CLARIFICATION]` restou no Technical Context — as três decisões de arquitetura já foram resolvidas em `/speckit-clarify` (ver `spec.md`, seção Clarifications: duração do timeout, representação da categoria de falha no modelo de dados, e recriação do container após timeout). Este documento registra a pesquisa técnica que sustenta a viabilidade dessas decisões no código real.

## Decisão 1: Mecanismo de timeout na chamada de inferência

**Decision**: Usar o parâmetro `timeout` do client `ollama.Client`, que repassa diretamente para o `httpx.Client` subjacente. Capturar `httpx.TimeoutException` (classe base de `ConnectTimeout`/`ReadTimeout`/`WriteTimeout`/`PoolTimeout`) em `_process_task`, antes do catch genérico.

**Rationale**: Verificado no código-fonte instalado (`Backend/.venv/Lib/site-packages/ollama/_client.py`, `BaseClient.__init__`): `ollama.Client(host=..., timeout=...)` cria `httpx.Client(base_url=..., timeout=timeout, ...)`. Isso significa que um `timeout` numérico passado na construção do client já impõe um limite de tempo de ponta a ponta (conexão + leitura da resposta) em toda chamada feita por aquele client — exatamente o comportamento exigido por FR-001, sem precisar de mecanismos externos (threads com watchdog, `signal.alarm`, etc.), que seriam mais complexos e menos portáveis entre Linux/Windows (RNF-03).

**Alternatives considered**:
- `signal.alarm`/`SIGALRM`: rejeitado — não funciona em threads não-principais nem no Windows, violando RNF-03 (portabilidade multiplataforma), que já é um requisito ativo do projeto (US-11b/RNF-03).
- `concurrent.futures.ThreadPoolExecutor` com `.result(timeout=...)` envolvendo a chamada ao Ollama: rejeitado — introduziria uma thread solta que continua rodando em segundo plano mesmo após o timeout "lógico" ser reportado (a chamada HTTP em si não seria cancelada), deixando o container com uma requisição pendente exatamente no cenário que FR-007 pede para evitar. O timeout nativo do `httpx` efetivamente aborta a conexão TCP, não apenas o `await`/`.result()` do lado do chamador.

## Decisão 2: Onde aplicar o timeout (client vs. chamada)

**Decision**: O timeout é configurado na construção do `OllamaService`/`Client` usado dentro de `_run_profile_cells` (`svc = OllamaService(host=..., timeout=INFERENCE_TIMEOUT_SECONDS)`), não em cada chamada individual a `generate`/`chat`.

**Rationale**: `_run_profile_cells` já cria um `OllamaService` novo a cada vez que o container do perfil é (re)criado (dentro do `while remaining` loop, a cada `with executor_container.iniciar_servico_restrito(...)`). Isso significa que definir o timeout uma vez na construção do client cobre automaticamente todas as células subsequentes processadas por aquele container, incluindo depois de um reinício por OOM ou por timeout — sem precisar espalhar o parâmetro por cada chamada a `svc.generate_response`/`svc.multimodal_chat`.

**Alternatives considered**: Passar `timeout` como parâmetro solto em cada chamada de `_process_task`: rejeitado — exigiria alterar a assinatura de `generate_response`/`multimodal_chat` em `OllamaService` e replicar o valor em múltiplos call sites, para nenhum ganho real já que o valor é sempre o mesmo (`INFERENCE_TIMEOUT_SECONDS`, fixo nesta US).

## Decisão 3: Reaproveitar o gatilho de reinício de container já existente para OOM

**Decision**: O bloco em `_run_profile_cells` que hoje detecta `"(OOM)" in error` e dá `break` no loop interno (forçando o `while remaining` externo a recriar o container via novo `with iniciar_servico_restrito`) passa a também disparar para `status == ExecutionStatus.TIMEOUT`.

**Rationale**: É o mecanismo exato que FR-007 pede (recriar o container antes da próxima célula) e já existe, testado (`test_oom_failure_has_no_retry_and_restarts_container`, `test_nunca_mais_de_um_container_ativo_com_reinicio_por_oom` em `Backend/tests/benchmarks/test_executor.py`). Nenhuma abstração nova é necessária — apenas estender a condição do `if` existente.

**Alternatives considered**: Criar um método dedicado `_restart_container_after_failure`: avaliado e rejeitado por violar o Princípio VI (simplicidade) — a lógica de restart já é, em essência, "sair do loop interno e deixar o `while remaining` externo recriar o container"; extrair isso em um método novo só para dois pontos de chamada (OOM e timeout) seria abstração prematura.

## Decisão 4: Categorização da falha no campo de motivo

**Decision**: Seguir o padrão de tag textual já em uso para OOM (`"... (OOM) ..."` dentro de `Execution.error`, verificado por `execute_all` via substring `"(OOM)" in error`) para também identificar falha de carregamento de modelo, com um prefixo próprio e consistente (ex.: `"Falha ao carregar modelo"`). Timeout não precisa de tag textual — usa o status `TIMEOUT` dedicado (já existente no enum), que é a forma mais direta e já suportada de categorização para esse caso.

**Rationale**: Decisão já tomada em `/speckit-clarify` (ver spec.md) priorizando reaproveitar o precedente do código em vez de expandir o enum `ExecutionStatus` para cada categoria — minimiza migração e mantém `get_progress`/`generate_results` simples (contagem por status, não por uma combinatória status×categoria).

**Alternatives considered**: Ver spec.md, Clarifications (opções B e C descartadas na pergunta 2).

## Decisão 5: Impacto em `AnalyticsService.calculate_statistics`

**Decision**: Nenhuma mudança necessária em `analytics_service.py`.

**Rationale**: Verificado no código atual (`Backend/benchmarks/services/analytics_service.py:103`): `calculate_statistics` já filtra estritamente por `status == "COMPLETED"` para compor `successful_runs`/estatísticas de latência. Ao mudar o status da célula pulada de `COMPLETED` para `SKIPPED`, ela passa a ser automaticamente excluída de `successful_executions`/`success_rate`/`latency_seconds` — o que é, na verdade, uma correção de um efeito colateral indesejado hoje (célula pulada infla artificialmente a taxa de sucesso), sem exigir nenhum código novo nessa camada.

## Decisão 6: `httpx` como dependência direta

**Decision**: Adicionar `httpx==0.28.1` (versão já instalada, confirmada via `venv`) a `Backend/requirements.txt`.

**Rationale**: Hoje `httpx` só está presente no ambiente como dependência transitiva de `ollama`. Como `benchmark_executor.py` passa a importar `httpx` diretamente (para capturar `httpx.TimeoutException`), a prática correta é declarar a dependência explicitamente, evitando quebra silenciosa caso uma futura atualização do pacote `ollama` deixe de depender de `httpx` ou mude de versão de forma incompatível.
