# Backend (Django)

O backend é um projeto Django 6 organizado em apps por domínio, expondo uma API REST via
Django REST Framework. Este documento detalha a estrutura, os modelos, os serviços e os
endpoints.

---

## 1. Estrutura de pastas

```
Backend/
├── config/                     # Projeto Django (settings, urls, wsgi/asgi)
├── benchmarks/                 # Domínio central
│   ├── models/                 # BenchmarkConfig, Execution, SlmModel, prompts, params, snapshot
│   ├── serializers/
│   ├── services/               # BenchmarkExecutor, OllamaService, AnalyticsService, import/export...
│   ├── repositories/
│   ├── views/                  # ViewSets (benchmark, execution, configuration, slm_model)
│   └── urls.py
├── hardware_profiles/          # Perfis de hardware + detecção do host
│   ├── models.py  services.py  views.py  serializers.py  urls.py
│   └── management/commands/seed_hardware_profiles.py
├── execucao_benchmark/         # Orquestração de containers Docker
│   ├── models.py (ExecutionLog)  services.py (ExecutorDeContainer)
├── ollama_metrics/             # Métricas de latência e recursos
│   ├── models.py (OllamaMetric, ResourceUsageSample)  services.py  views.py
├── tests/                      # Testes (benchmarks, hardware_profiles, integration)
├── Dockerfile  entrypoint.sh  requirements.txt  manage.py  pytest.ini
```

---

## 2. Configuração (`config/settings.py`)

- **Apps instalados**: `rest_framework`, `drf_spectacular`, `corsheaders` +
  `benchmarks`, `hardware_profiles`, `execucao_benchmark`, `ollama_metrics`.
- **Banco**: SQLite; caminho configurável por `DJANGO_DB_PATH` (volume em produção).
- **Segurança**: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` vêm do ambiente (`.env`).
- **CORS**: `localhost:3000` liberado por padrão + origens de `DJANGO_CORS_ALLOWED_ORIGINS`;
  header extra `ngrok-skip-browser-warning` permitido.
- **OpenAPI**: `drf-spectacular` com título *"Edge SLM Benchmark Framework API"*.
- **Parâmetro de domínio**: `MAX_HARDWARE_PROFILES_PER_BENCHMARK = 5` (US-10).
- **Limiar de overhead do orquestrador**: `ORCHESTRATOR_OVERHEAD_THRESHOLD_PERCENT`
  (default `5`, sobrescrevível por env var) — % do orçamento de CPU/RAM do perfil acima
  do qual uma célula é sinalizada como possivelmente contaminada (RNF-01).
- **Logging**: handler JSON no console para os loggers dos apps.

---

## 3. Modelos (ORM)

### App `benchmarks`

| Modelo | Descrição |
|--------|-----------|
| `BenchmarkConfig` | Configuração raiz. PK UUID. M2M com `SlmModel` (1–3) e `HardwareProfile` (1–5). OneToOne com `GenerationParameters`. `number_of_executions` (N), `timeout_seconds`, `status` (DRAFT/READY/RUNNING/COMPLETED/CANCELLED). |
| `SlmModel` | Modelo Ollama (`name`, `tag`, `exact_version`, `family`, `size`, `model_type`: TEXT/MULTIMODAL/VISION_LANGUAGE). Nome segue padrão Ollama sem tag. |
| `GenerationParameters` | `temperature`, `seed`, `num_predict`, `num_ctx`, `repeat_penalty`, `top_k`, `top_p`, `fixed_for_all`. Método `get_ollama_payload()` traduz para `options` do Ollama. |
| `TextPrompt` | Prompt textual (`label`, `text` ≤5000 chars, `expected_response` opcional). FK para `BenchmarkConfig`. |
| `MultimodalPrompt` | Herda de `TextPrompt`; adiciona `image_base64`, `image_format`, `image_size` (≤10 MB, ≤4096²), `can_be_skipped`. Valida imagem com Pillow. |
| `Execution` | **Célula**: FK para benchmark (CASCADE), `model` (PROTECT), `hardware_profile` (SET_NULL), `prompt`. `attempt_number`, `generated_response`, `response_time`, `generated_tokens`, `metrics` (JSON), `status` (7 estados), `error`. |
| `BenchmarkConfiguration` | **Snapshot imutável** (value object): `full_config` (JSON), `checksum` SHA-256, `file_format` (JSON/YAML), `version`. Recusa alteração após persistir; export/import JSON/YAML. |
| `RunEnvironmentSnapshot` | **Snapshot imutável por rodada** (RNF-02): FK `benchmark` + `run_number` (únicos juntos), `docker_version`, `ollama_version` (+ flags `*_determined`, `False` quando a leitura falhou) e `generation_parameters_snapshot` (cópia de `GenerationParameters.to_dict()` no início da rodada — `GenerationParameters` é mutável e sem histórico). Recusa alteração após persistir. |

### App `hardware_profiles`

| Modelo | Descrição |
|--------|-----------|
| `HardwareProfile` | `name` (slug único), `vcpus` (≥1), `ram_mb` (≥1). Propriedade `ram_display`. |

### App `execucao_benchmark`

| Modelo | Descrição |
|--------|-----------|
| `ExecutionLog` | Registro do container: FK `profile` (SET_NULL), `image`, `container_id`, `exit_code`, `oom_killed`, `cgroup_memory_limit_bytes` (prova do limite), `duration_seconds`, `logs`. |

### App `ollama_metrics`

| Modelo | Descrição |
|--------|-----------|
| `OllamaMetric` | Métrica **por repetição**: FK opcional `execution_log`, `execution_id` (string, correlação com `benchmarks.Execution`), `model_name`, `repetition_number`, durações brutas (ns), `tokens_per_second`, `ttft_ms`, `model_disk_size_bytes`, `generated_response_text`, `raw_response`, `has_missing_fields`. |
| `ResourceUsageSample` | Consumo **por inferência**: `execution_id`, `peak_ram_mb`, `avg_cpu_percent`, `sampling_method` (docker_stats/psutil_host/unavailable), clock (`avg/min_cpu_freq_mhz`), temperatura (`avg/max_temperature_celsius`), `throttling_suspected` + `throttling_reason`, `raw_samples`. |
| `OrchestratorOverheadSample` | Overhead **do próprio processo orquestrador** por inferência (RNF-01), medido em paralelo e separado do container do modelo: `execution_id` (string, mesma convenção acima), `repetition_number`, `peak_ram_mb`, `avg_cpu_percent`, `sample_count`. O % do orçamento do perfil é calculado na leitura, não persistido. |

---

## 4. Serviços (lógica de negócio)

### `benchmarks/services/`

- **`BenchmarkExecutor`** — orquestrador. Métodos-chave:
  - `prepare_executions()` — monta a matriz `perfil × modelo × prompt × N` de `Execution`.
  - `execute_all()` — loop sequencial por perfil; sobe container, roda células, coleta
    métricas, trata OOM/timeout/retry, atualiza status.
  - `execute_next()`, `cancel_benchmark()`, `pause_benchmark()`, `resume_benchmark()`.
  - `get_progress()` — percentual e contagem por status.
  - `generate_results()` — estatísticas agregadas via `AnalyticsService`, mais o bloco
    `orchestrator_overhead` por célula e o bloco `environment` da rodada atual (RNF-01/02).
  - Em cada rodada, grava um `RunEnvironmentSnapshot` quando o primeiro container fica
    pronto (reaproveita o existente em rodada retomada); nenhuma falha de captura
    derruba o benchmark.
- **`ReproducibilityService`** — `check(benchmark, run_a, run_b)` compara duas rodadas do
  mesmo benchmark (RNF-02): primeiro um **gate de configuração-base** (modelos, perfis,
  prompts e parâmetros de geração efetivamente usados em cada rodada — recusa com
  `ConfigBaseMismatchError` se divergirem), depois o veredito de equivalência de latência
  (Mann-Whitney U de US-20b) e a divergência de versão Docker/Ollama, só informativa.
- **`OllamaService`** — wrapper do SDK Ollama: `generate_response`, `multimodal_chat`,
  `list_models`, `get_model_info`, `pull_model` (stream), `test_connection`, `get_version`
  (`GET /api/version`, `None` se ilegível). Normaliza a resposta Pydantic para dict
  serializável.
- **`AnalyticsService`** — estatística: média, desvio-padrão, IC 95%, p95 de latência,
  tokens/s, taxa de sucesso e qualidade da resposta (exact match, contains, Jaccard).
- **`ConfigurationExporter` / `ConfigurationImporter`** — snapshot JSON/YAML.
- **`ConfigurationValidator`** — validação completa do benchmark (limites, avisos).
- **`ModelFactory`** — criação de modelos SLM.

### `execucao_benchmark/services.py`

- **`ExecutorDeContainer`** — ciclo de vida de containers Docker:
  - `iniciar_servico_restrito()` (context manager) — sobe container de longa duração
    (Ollama) com `nano_cpus` e `mem_limit`/`memswap_limit` do perfil; garante `stop`+`remove`.
  - `obter_porta_publicada()` — descobre a porta `11434` mapeada (com retry).
  - `verificou_oom()` — lê `State.OOMKilled` do container.
  - `rodar_container()` — variante one-shot para jobs que terminam sozinhos.
- **`HardwareSimples`** (dataclass) — CPU e memória do perfil.
- **`docker_esta_rodando()`** — health check do Docker Engine.
- **`obter_versao_docker()`** — versão do Docker Engine, ou `None` se ilegível (RNF-02).

### `ollama_metrics/services.py`

- `registrar_repeticao()` — extrai durações da resposta Ollama, calcula tokens/s e TTFT,
  persiste `OllamaMetric`.
- `registrar_amostragem_recursos()` / `medir_recursos_durante()` — amostragem em thread
  paralela à inferência (RAM pico, CPU% médio, clock, temperatura, throttling).
- `obter_tamanho_em_disco_do_modelo()` — tamanho do modelo em disco (com cache em memória).
- `medir_overhead_orquestrador_durante()` / `registrar_amostragem_overhead_orquestrador()` —
  amostra CPU%/RSS do processo orquestrador (RNF-01). Compõe com `medir_recursos_durante`
  ao redor da mesma inferência, sem chamá-la duas vezes.
- `calcular_overhead_orquestrador_percentual()` / `agregar_overhead_orquestrador()` — % do
  orçamento do perfil e se passou do limiar; campos de orçamento viram `None` quando o perfil
  da célula foi excluído.

### `hardware_profiles/services.py`

- `get_host_hardware()` — via `psutil`, retorna vCPUs, RAM total, RAM reservada ao SO
  (10%, mín. 512 MB) e RAM utilizável. Lança `HardwareDetectionError` (HTTP 503) em falha.

---

## 5. API REST

Base: **`/api/v1/`**. Documentação interativa: **`/api/docs/`** (Swagger) e **`/api/redoc/`**;
schema OpenAPI em **`/api/schema/`**.

### Hardware Profiles — `/api/v1/hardware-profiles/`

| Método | Rota | Descrição |
|--------|------|-----------|
| `GET` | `/` | Lista perfis (ordem alfabética). |
| `POST` | `/` | Cria perfil — valida nome (slug único) e vCPUs/RAM contra o host. |
| `GET` | `/{id}/` | Detalha perfil. |
| `PUT`/`PATCH` | `/{id}/` | Edita perfil (revalida capacidade do host). |
| `DELETE` | `/{id}/?confirm=true` | Exclui (exige `confirm=true`; não apaga histórico). |
| `GET` | `/host-info/` | Detecta hardware real do host (vCPUs, RAM total/utilizável). |

### Benchmarks — `/api/v1/benchmarks/`

Router DRF com os basenames `benchmarks`, `modelos`, `execucoes`, `configuracoes`.

| Método | Rota | Descrição |
|--------|------|-----------|
| `GET`/`POST` | `benchmarks/` | Lista / cria configuração de benchmark. |
| `GET`/`PUT`/`PATCH`/`DELETE` | `benchmarks/{id}/` | CRUD da configuração. |
| `POST` | `benchmarks/{id}/executar/` | **Inicia a execução** (sequencial). 400 sem perfil, 409 já rodando, 503 Docker indisponível. |
| `GET` | `benchmarks/{id}/progresso/` | Progresso (percentual e contagem por status). |
| `GET` | `benchmarks/{id}/resultados/` | Estatísticas agregadas, com `orchestrator_overhead` por célula e `environment` (versões da rodada atual). |
| `GET` | `benchmarks/{id}/reprodutibilidade/?run_a=&run_b=` | Verificação de reprodutibilidade entre duas rodadas (padrão: as duas mais recentes). 400 para rodada indisponível ou configuração-base divergente (com `config_base_diff`). |
| `GET` | `modelos/` (+ CRUD) | Modelos SLM. |
| `GET` | `execucoes/?benchmark={id}` | Células individuais (com perfil sob o qual rodaram). |
| `POST` | `execucoes/{id}/cancelar/` | Cancela uma célula PENDING/RUNNING. |
| `GET` | `configuracoes/{id}/` | Snapshot de configuração. |
| `POST` | `configuracoes/exportar/` | Exporta configuração (JSON/YAML). |

> **`ollama_metrics` e `execucao_benchmark`** não expõem rotas no `config/urls.py` — seus
> ViewSets/serviços são usados **internamente** pelo fluxo de execução. As métricas são
> consultadas indiretamente (ex.: pelo campo `metrics` das `Execution`) ou pelo admin.

---

## 6. Testes

```
tests/
├── benchmarks/          # test_api, test_executor, test_core_services, test_analytics_io, ...
├── hardware_profiles/   # test_models, test_serializers, test_services, test_views
└── integration/         # test_docker_real.py (integração com Docker real)
```

Rodar: `pytest` (config em `Backend/pytest.ini`, via `pytest-django`).

---

## 7. Deploy

- **`Dockerfile`**: `python:3.12-slim`, instala `requirements.txt`, expõe `8000`.
- **`entrypoint.sh`**: aplica migrations (`migrate --noinput`) e sobe `gunicorn` com 3 workers.
- **`docker-compose.yml`**: serviço `edge-slm-backend`, monta `docker.sock` e `~/.ollama`,
  volume `backend_data` para o SQLite. Ver [setup.md](./setup.md).
