# Quickstart: Validação de Cold Start vs Warm Inference

## Pré-requisitos

- Mesmos pré-requisitos da US-10/US-12 (`specs/010-iniciar-execucao-benchmark/quickstart.md`, `specs/012-tratar-falhas-execucao/quickstart.md`): Docker rodando, Django server ativo, Ollama com ao menos um modelo baixado, `SlmModel` cadastrado.
- Um benchmark configurado com **ao menos 2 modelos** e **N ≥ 3 repetições** — necessário para observar a diferença entre a execução cold (a 1ª) e as warm (as demais) de cada modelo, e a troca de modelo dentro do mesmo perfil.
- ⚠️ Antes de tudo, confirmar que a regressão pré-existente em `BenchmarkConfig.timeout_seconds` (research.md, Decisão 5) já foi corrigida — sem isso, `executar/` falha com `AttributeError` em qualquer benchmark real.

## Cenários de Validação

### 1. Rodar um benchmark e conferir a classificação cold/warm por execução

```bash
curl -X POST http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/executar/
curl http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>
```

**Resultado esperado**: para cada modelo, exatamente a primeira execução processada (menor `attempt_number` dentre as bem-sucedidas, considerando a ordem de processamento por perfil) tem `is_cold_start=true`; as demais execuções `COMPLETED` do mesmo modelo têm `is_cold_start=false`. Execuções `FAILED`/`TIMEOUT`/`SKIPPED`/`CANCELLED` têm `is_cold_start=null`.

---

### 2. Conferir que a troca de modelo produz um novo cold start

Com um benchmark de 2+ modelos no mesmo perfil:

```bash
curl http://localhost:8000/api/v1/benchmarks/execucoes/?benchmark=<id>&model=<segundo_modelo_id>
```

**Resultado esperado**: a primeira execução do segundo modelo também tem `is_cold_start=true`, mesmo que o primeiro modelo já tivesse execuções `is_cold_start=false` registradas antes da troca. Nos logs estruturados do servidor, é possível observar o descarregamento explícito do primeiro modelo (`logger` do `benchmarks`) antes da primeira chamada do segundo.

---

### 3. Conferir que as estatísticas principais excluem o cold start

```bash
curl http://localhost:8000/api/v1/benchmarks/benchmarks/<id>/resultados/
```

**Resultado esperado**: dentro de `analytics`, `latency_seconds`/`throughput_tps` são calculados apenas sobre as execuções warm; `cold_start_count` reflete quantas execuções foram excluídas por serem cold start; `warm_sample_size` é `successful_executions - cold_start_count`; `has_sufficient_warm_samples` é `true` sempre que `warm_sample_size > 0`.

---

### 4. Provocar a reclassificação por reinício de container (opcional, requer cenário de falha)

Reaproveitando o mesmo mecanismo de força de OOM/timeout já usado na validação da US-12 (`specs/012-tratar-falhas-execucao/quickstart.md`, cenário 4): force um timeout ou OOM numa célula no meio do processamento de um perfil com múltiplas repetições restantes do mesmo modelo.

**Resultado esperado**: a célula seguinte do mesmo modelo, após o reinício do container do perfil, volta a ter `is_cold_start=true` — mesmo que esse modelo já tivesse execuções warm antes da falha.

⚠️ **Achado durante a validação real (T029)**: esse cenário não é praticável de ponta a ponta com timeout real — o tempo de carregamento a frio do modelo (ex.: ~16s medido para `llama3.2:1b` neste hardware) é também o tempo que qualquer tentativa *após* o reinício do container vai levar (ela também é cold, num container novo). Não existe uma janela de `timeout_seconds` pequena o bastante pra estourar na 1ª tentativa mas grande o bastante pra deixar a 2ª (cold, pós-reinício) completar — ambas vão estourar igual. A validação determinística real deste comportamento é via testes automatizados com mock (`test_oom_failure_has_no_retry_and_restarts_container`/`test_timeout_failure_has_no_retry_and_restarts_container`, US-12/US-13b), que controlam o tempo de resposta artificialmente em vez de depender de quanto um modelo real leva pra carregar.

---

## Verificação via testes automatizados

```bash
cd Backend
.\.venv\Scripts\pytest tests/benchmarks/test_executor.py tests/benchmarks/test_analytics_io.py -v
```

Cobre, com mocks do client `ollama`/SDK `docker` (sem depender de medir residência de memória real):

- Primeira execução de um modelo marcada `is_cold_start=True`; execuções seguintes do mesmo modelo `is_cold_start=False`.
- Troca de modelo dentro do mesmo perfil: `unload_model` chamado para o modelo anterior antes da primeira chamada do novo modelo; nova execução marcada `is_cold_start=True`.
- Reinício de container (OOM/timeout, cenário já coberto pela US-12) reclassifica a próxima execução do modelo afetado como `is_cold_start=True`.
- `keep_alive=-1` explícito em toda chamada de inferência despachada por `_run_profile_cells` (assert nos mocks de `generate_response`/`multimodal_chat`).
- `AnalyticsService.calculate_statistics` exclui execuções `is_cold_start=True` de `latency_seconds`/`throughput_tps`, mas não de `success_rate`/`successful_executions`.
- `AnalyticsService.calculate_statistics` sinaliza `has_sufficient_warm_samples=False` quando todas as execuções bem-sucedidas de uma célula/lista são cold start (ex.: N=1).
- Regressão: suíte completa de `test_executor.py` (hoje quebrada no `main` pela regressão de `BenchmarkConfig.timeout_seconds`, ver research.md Decisão 5) volta a passar 100%.
