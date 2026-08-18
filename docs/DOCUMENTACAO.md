# Edge Computing LLM — Documentação Técnica

> Framework de avaliação (benchmark) de **SLMs** (Small Language Models) executados em
> **ambientes edge simulados**. Mede latência, throughput, consumo de recursos
> (RAM/CPU/temperatura) e qualidade de resposta de modelos servidos pelo **Ollama**,
> executando cada inferência dentro de um **container Docker restrito** a um perfil de
> hardware (vCPUs/RAM) — reproduzindo, num servidor comum, as limitações de um dispositivo
> de borda.

## Links do projeto

| Recurso | URL |
|---------|-----|
| **Frontend (deploy)** | https://edge-computing-llm.vercel.app/hardware |
| **Backend (API)** | https://163.176.56.31:8000/api/v1/hardware-profiles/?format=json |
| **Repositório (GitHub)** | https://github.com/juniorpb/edge-computing-llm |
| **Board do Jira** | https://virtus-cc.atlassian.net/jira/software/projects/SCRUM/boards/1 |

## Time

| Nome | E-mail |
|------|--------|
| Arthur Guedes Taveira | arthur.taveira@embedded.ufcg.edu.br |
| Carlos Elias Fialho de Lima | carlos.lima@embedded.ufcg.edu.br |
| Jefferson Ribeiro Brasil | jefferson.brasil@embedded.ufcg.edu.br |
| Ingrid Honório da Silva | ingrid.honorio@embedded.ufcg.edu.br |
| Luiz Oliveira de Souza Neto | luiz.souza@embedded.ufcg.edu.br |
| Thiago Dantas | thiago.dantas@embedded.ufcg.edu.br |

---

**Sumário**

0. [Links do projeto](#Links-do-projeto) · [Time](#Time)
1. [Visão geral](#1.-Visão-geral)
2. [Stacks e tecnologias](#2.-Stacks-e-tecnologias)
3. [Arquitetura em camadas](#3.-Arquitetura-em-camadas)
4. [Domínios arquiteturais e suas ligações](#4.-Domínios-arquiteturais-e-suas-ligações)
5. [Modelo de dados](#5.-Modelo-de-dados)
6. [Fluxo de execução de um benchmark](#6.-Fluxo-de-execução-de-um-benchmark)
7. [Backend (Django)](#7.-Backend-(Django))
8. [Frontend (Next.js)](#8.-Frontend-(Next.js))
9. [Como as partes se conectam (runtime)](#9.-Como-as-partes-se-conectam-(runtime))
10. [Setup e execução](#10.-Setup-e-execução)
11. [Decisões arquiteturais](#11.-Decisões-arquiteturais)
12. [Observabilidade e troubleshooting](#12.-Observabilidade-e-troubleshooting)

---

## 1. Visão geral

### O que o sistema faz

1. O usuário cadastra **perfis de hardware** (ex.: `raspberry-pi-4` = 4 vCPUs, 2 GB RAM),
   validados contra a capacidade real da máquina host.
2. Monta uma **configuração de benchmark**: 1–3 modelos SLM, 1–5 perfis de hardware,
   prompts (texto ou multimodais), parâmetros de geração e número de repetições (N).
3. Dispara a execução. O backend monta a matriz `modelo × perfil × prompt × N` e roda cada
   célula **sequencialmente**, subindo um container Ollama limitado ao perfil da célula.
4. Para cada inferência, coleta métricas de latência (tokens/s, TTFT), consumo de recursos
   (pico de RAM, CPU% médio, clock, temperatura, throttling) e qualidade da resposta.
5. Expõe progresso, resultados agregados e as células individuais via API REST, consumidos
   por um dashboard web.

### Visão em uma imagem

```
  Usuário
     |
     v
+-------------------+     HTTP/JSON        +----------------------+
|     Frontend      |  REST /api/v1        |       Backend        |
|  Next.js 16 /     | -------------------> |  Django 6 + DRF      |
|  React 19         |                      |                      |
+-------------------+                      +----------+-----------+
                                                      |
                          SDK Docker (docker.sock)    |    ORM
                                                      v                 v
                                       +------------------------+   +-----------+
                                       | Containers Ollama      |   |  SQLite   |
                                       | restritos por perfil   |   | db.sqlite3|
                                       |  (HTTP :11434)         |   +-----------+
                                       +------------------------+
```

### Estrutura de pastas (raiz)

```
edge-computing-llm/
├── Backend/            # API Django + orquestração de benchmarks
├── Frontend/           # Dashboard Next.js
├── specs/              # Especificações por User Story (spec-driven development)
├── docker-compose.yml  # Sobe o backend com acesso ao Docker do host
├── .env.example        # Modelo de variáveis de ambiente
└── docs/               # Documentação
```

> **Sobre `specs/`**: o projeto segue *spec-driven development*. Cada pasta
> (`001-criar-perfil-hardware`, `010-iniciar-execucao-benchmark`, etc.) contém a
> especificação funcional (`spec.md`), plano (`plan.md`), modelo de dados (`data-model.md`),
> pesquisa de decisões (`research.md`) e tarefas (`tasks.md`) de uma User Story. São a fonte
> de verdade dos requisitos, referenciados no código como `US-01`, `US-10`, `FR-002`, etc.

---

## 2. Stacks e tecnologias

### Backend — API e orquestração

| Tecnologia | Versão | Papel |
|-----------|--------|-------|
| Python | 3.12 | Linguagem do backend (`python:3.12-slim`). |
| Django | 6.0.6 | Framework web / ORM / admin. Estrutura em apps por domínio. |
| Django REST Framework | 3.16.0 | Camada de API REST (ViewSets, Serializers, Routers). |
| drf-spectacular | 0.30.0 | Schema OpenAPI 3 + UIs Swagger e Redoc. |
| django-cors-headers | 4.9.0 | CORS para o frontend consumir a API de outra origem. |
| ollama (SDK Python) | 0.6.2 | Cliente da API do Ollama (`generate`, `chat`, `list`, `pull`, `show`). |
| docker (SDK Python) | 7.1.0 | Cria/gerencia os containers Ollama restritos (limites de CPU/RAM via cgroup). |
| httpx | 0.28.1 | Cliente HTTP subjacente; detecção de timeout de inferência. |
| psutil | 7.0.0 | Detecção do hardware do host e amostragem de CPU/RAM/clock/temperatura. |
| Pillow | 12.2.0 | Validação/decodificação de imagens dos prompts multimodais. |
| PyYAML | 6.0.3 | Export/import de snapshots de configuração em YAML. |
| gunicorn | 23.0.0 | Servidor WSGI de produção (3 workers). |
| python-json-logger | 3.3.0 | Logging estruturado em JSON. |
| pytest / pytest-django | 8.4.0 / 4.11.1 | Testes (unitários, de API e de integração com Docker real). |
| SQLite | — | Banco de dados (arquivo `db.sqlite3` em volume persistente). |

### Frontend — Dashboard

| Tecnologia | Versão | Papel |
|-----------|--------|-------|
| Next.js | 16.2.10 | Framework React (App Router). React Compiler habilitado. |
| React | 19.2.4 | Biblioteca de UI. |
| TypeScript | ^5 | Tipagem estática. |
| Tailwind CSS | ^4 | Estilização utilitária. |
| shadcn/ui + Radix UI | 4.12.0 / 1.6.1 | Sistema de componentes acessíveis. |
| lucide-react | 1.23.0 | Ícones. |
| framer-motion | 12.43.0 | Animações (sidebar, transições). |
| next-themes | 0.4.6 | Alternância de tema claro/escuro. |
| sonner | 2.0.7 | Notificações (toasts). |
| ESLint | ^9 | Linting (`eslint-config-next`). |

### Infraestrutura e ferramentas

| Tecnologia | Papel |
|-----------|-------|
| Docker / Docker Compose | Empacota o backend e dá a ele acesso ao Docker do host (Docker-outside-of-Docker). |
| Ollama (`ollama/ollama`) | Runtime de inferência dos SLMs; roda dentro de cada container restrito. |
| ngrok | Túnel HTTPS para expor o backend ao frontend em desenvolvimento/demo. |
| Oracle Cloud (VPS) | Host de deploy referenciado no `.env.example`. |
| Git / GitHub | Versionamento; histórico organizado por User Story / PRs. |

### Integrações externas

- **Ollama API** (`http://<container>:11434`) — inferência de texto (`/api/generate`) e
  multimodal (`/api/chat`), listagem (`/api/tags`) e metadados (`/api/show`).
- **Docker Engine API** (via `/var/run/docker.sock`) — criação, inspeção e remoção de
  containers com limites de cgroup, leitura de estado de OOM e porta publicada.
- **Sistema operacional do host** (via `psutil`) — vCPUs, memória total, frequência de CPU e
  sensores de temperatura.

---

## 3. Arquitetura em camadas

```
+----------------------------------------------------------------+
|  CAMADA DE APRESENTAÇÃO                                         |
|  Frontend — Next.js 16 / React 19 (Dashboard, App Router)      |
+----------------------------------------------------------------+
                         |  HTTP / JSON
                         v
+----------------------------------------------------------------+
|  CAMADA DE API (Backend Django)                                |
|                                                                |
|   Views / ViewSets (DRF)  -->  Serializers  -->  Models/ORM    |
|            |                                                   |
|            +----------->  Serviços de domínio                  |
|                          (orquestração, analytics,             |
|                           docker, métricas)                    |
+----------------------------------------------------------------+
                         |
                         v
+----------------------------------------------------------------+
|  CAMADA DE INFRAESTRUTURA (host)                               |
|                                                                |
|   Docker Engine (docker.sock)   SQLite   Host/psutil          |
|          |                                                     |
|          v                                                     |
|   Containers Ollama restritos (1 por perfil, sequencial)      |
+----------------------------------------------------------------+
```

O backend segue uma organização em **camadas** dentro de cada app Django:
`views → serializers → services → models`. A lógica de negócio pesada (orquestração, Docker,
coleta de métricas, estatística) vive em **serviços**, mantendo as views finas.

---

## 4. Domínios arquiteturais e suas ligações

O backend é dividido em **4 domínios** (apps Django), cada um com uma responsabilidade clara.

```
                          +--------------------------------------+
                          |   benchmarks  (DOMÍNIO CENTRAL)      |
                          |                                      |
                          |  Config. de benchmark, modelos SLM,  |
                          |  prompts, parâmetros, Execution      |
                          |  (células), orquestração + analytics |
                          +--------------------------------------+
                            |            |                 |
        M2M: associa perfis |            | chama para      | registra latência
        (1–5, obrigatório)  |            | subir container | e recursos de cada
                            v            | restrito ao     | repetição
              +---------------------+    | perfil da       v
              |  hardware_profiles  |    | célula   +----------------------+
              |                     |    |          |   ollama_metrics     |
              |  Perfis de hardware |    |          |                      |
              |  (vCPUs/RAM)        |    |          |  OllamaMetric        |
              |  validados vs host  |    |          |  (latência/throughput)|
              |  real (psutil)      |    |          |  ResourceUsageSample |
              +---------------------+    |          |  (recursos/throttling)|
                     ^                   v          +----------------------+
                     |          +---------------------+       |
      ExecutionLog   |          | execucao_benchmark  |       | OllamaMetric
      referencia o   +----------|                     |<------+ referencia
      perfil (FK,               |  Ciclo de vida dos  |  FK     ExecutionLog
      SET_NULL)                 |  containers Docker  | opcional (FK opcional)
                                |  restritos + Log    |
                                +---------------------+

      (ollama_metrics <···> benchmarks: correlação por execution_id
       string — acoplamento fraco intencional, sem FK)
```

### Responsabilidade de cada domínio

| Domínio (app) | Responsabilidade | Depende de |
|---------------|------------------|------------|
| **hardware_profiles** | CRUD de perfis de hardware (vCPUs/RAM); detecta a capacidade real do host (`psutil`) e valida que o perfil cabe nela. É o vocabulário de "limites de borda". | — (base) |
| **benchmarks** | **Domínio central.** Configuração do benchmark (modelos, prompts texto/multimodais, parâmetros, N), a matriz de `Execution` (células), a orquestração (`BenchmarkExecutor`) e a estatística (`AnalyticsService`). | hardware_profiles, execucao_benchmark, ollama_metrics |
| **execucao_benchmark** | Ciclo de vida de containers Docker restritos por CPU/RAM (`ExecutorDeContainer`) e o registro `ExecutionLog` (container, OOM, limite de cgroup, logs). | hardware_profiles |
| **ollama_metrics** | Métricas **por repetição**: `OllamaMetric` (tokens/s, TTFT, durações brutas do Ollama) e `ResourceUsageSample` (pico de RAM, CPU% médio, clock, temperatura, throttling térmico). | execucao_benchmark |

### Natureza das ligações

- **benchmarks → hardware_profiles** — ligação forte por ORM: `BenchmarkConfig` tem um
  `ManyToManyField` para `HardwareProfile` (1 a 5 perfis, obrigatório desde a US-10). Cada
  `Execution` também aponta o perfil sob o qual rodou (`ForeignKey`, `SET_NULL`).
- **benchmarks → execucao_benchmark** — ligação por chamada de serviço: o `BenchmarkExecutor`
  importa `ExecutorDeContainer`/`HardwareSimples`/`docker_esta_rodando`.
- **benchmarks → ollama_metrics** — ligação por chamada de serviço: após cada inferência, o
  executor chama `registrar_repeticao(...)` e `registrar_amostragem_recursos(...)`.
- **execucao_benchmark → hardware_profiles** — `ExecutionLog.profile` é `ForeignKey`
  (`SET_NULL`: apagar um perfil não apaga o histórico de execução).
- **ollama_metrics → execucao_benchmark** — `OllamaMetric.execution_log` é `ForeignKey`
  opcional.
- **ollama_metrics ⇢ benchmarks (acoplamento fraco intencional)** — as métricas guardam o id
  da `Execution` como **string** (`execution_id`), não como FK, para não acoplar o app de
  métricas à estrutura interna de `benchmarks`. Permite cruzar latência × consumo de recursos
  pela mesma chave (célula = modelo+prompt, repetição = `attempt_number`).

---

## 5. Modelo de dados

### Entidades e relações

```
HardwareProfile ──< (M2M 1–5) >── BenchmarkConfig ──1:1── GenerationParameters
       |                               |    |    |
       | FK SET_NULL                   |    |    +──0:1── BenchmarkConfiguration (snapshot imutável)
       |                               |    |
       v                               |    +──< (M2M 1–3) SlmModel
   Execution ──FK PROTECT──> SlmModel  |
       |  ^                            +──< FK TextPrompt ──0:1── MultimodalPrompt (herança)
       |  |                            +──< FK CASCADE Execution
       |  +── FK (prompt)
       |
   ExecutionLog ──FK SET_NULL──> HardwareProfile
       |
       +──< FK opcional ── OllamaMetric
       +··< por execution_id (string) ·· ResourceUsageSample
```

### Conceitos-chave

- **Célula (`Execution`)** — combinação única de `perfil × modelo × prompt × tentativa`. A
  matriz completa de um benchmark é `perfis × modelos × prompts × N` células.
- **Snapshot imutável (`BenchmarkConfiguration`)** — *value object* com `checksum` SHA-256 do
  `full_config`; recusa alteração após persistir. Garante reprodutibilidade da configuração,
  exportável em JSON/YAML.
- **`GenerationParameters`** — temperatura, seed, `num_ctx`, `top_k`/`top_p`, etc.,
  traduzidos para o payload de `options` do Ollama. Por padrão `fixed_for_all` (mesmos
  parâmetros para todos os modelos), garantindo comparação justa.

### Principais campos por modelo

| Modelo | Campos relevantes |
|--------|-------------------|
| `HardwareProfile` | `name` (slug único), `vcpus` (≥1), `ram_mb` (≥1), `ram_display`. |
| `BenchmarkConfig` | PK UUID, `name`, `number_of_executions` (N), `timeout_seconds`, `status` (DRAFT/READY/RUNNING/COMPLETED/CANCELLED), M2M `slm_models` (1–3) e `hardware_profiles` (1–5), 1:1 `generation_parameters`, `snapshot`. |
| `SlmModel` | `name`, `tag`, `exact_version`, `family`, `size`, `model_type` (TEXT/MULTIMODAL/VISION_LANGUAGE), `is_downloaded`. |
| `GenerationParameters` | `temperature`, `seed`, `num_predict`, `num_ctx`, `repeat_penalty`, `top_k`, `top_p`, `fixed_for_all`. |
| `TextPrompt` | `label`, `text` (≤5000 chars), `expected_response` (opcional), FK `benchmark_config`. |
| `MultimodalPrompt` | herda `TextPrompt` + `image_base64`, `image_format`, `image_size` (≤10 MB, ≤4096²), `can_be_skipped`. |
| `Execution` | PK UUID, FKs (benchmark CASCADE, model PROTECT, hardware_profile SET_NULL, prompt), `attempt_number`, `generated_response`, `response_time`, `generated_tokens`, `metrics` (JSON), `status` (7 estados), `error`. |
| `BenchmarkConfiguration` | `full_config` (JSON), `checksum` SHA-256, `file_format` (JSON/YAML), `version`, imutável. |
| `ExecutionLog` | FK `profile` (SET_NULL), `image`, `container_id`, `exit_code`, `oom_killed`, `cgroup_memory_limit_bytes`, `duration_seconds`, `logs`. |
| `OllamaMetric` | FK opcional `execution_log`, `execution_id` (string), `model_name`, `repetition_number`, durações brutas (ns), `tokens_per_second`, `ttft_ms`, `model_disk_size_bytes`, `generated_response_text`, `raw_response`. |
| `ResourceUsageSample` | `execution_id`, `peak_ram_mb`, `avg_cpu_percent`, `sampling_method`, clock (`avg/min_cpu_freq_mhz`), temperatura (`avg/max_temperature_celsius`), `throttling_suspected` + `throttling_reason`. |

---

## 6. Fluxo de execução de um benchmark

Este é o caminho crítico que amarra os quatro domínios. Ele é **estritamente sequencial**:
nunca há dois containers restritos rodando ao mesmo tempo no host (decisão da US-10/US-11b —
paralelizar falsearia a medição de recursos).

```
Frontend                Backend (BenchmarkExecutor)              Docker / Ollama
   |                              |                                     |
   |  POST /benchmarks/{id}/executar/                                   |
   |----------------------------->|                                     |
   |                              | valida perfis (1–5) + docker_esta_rodando()
   |                              | prepare_executions() -> cria matriz Execution (PENDING)
   |                              | status = RUNNING                    |
   |                              |                                     |
   |                        [ para cada PERFIL de hardware ]            |
   |                              | iniciar_servico_restrito()          |
   |                              |------------------------------------>| docker run
   |                              |                                     | (limites cgroup)
   |                              | _wait_for_service_ready()           |
   |                              |                                     |
   |                        [ para cada CÉLULA (modelo × prompt × N) ]  |
   |                              | generate_response()/multimodal_chat |
   |                              |------------------------------------>| HTTP :11434
   |                              |<------------------------------------| resposta + durações
   |                              | registrar_amostragem_recursos()     |
   |                              | registrar_repeticao()               |
   |                              | analisa qualidade + salva Execution |
   |                              |   (COMPLETED / FAILED / TIMEOUT)    |
   |                              | se OOM/TIMEOUT: reinicia container antes da próxima célula
   |                              |                                     |
   |                              | stop + remove (finally)             |
   |                              | status = COMPLETED                  |
   |<-----------------------------| progresso                           |
   |  GET /benchmarks/{id}/progresso/   (polling)                       |
   |  GET /execucoes/?benchmark={id}    (células detalhadas)            |
```

### Tratamento de falhas (US-12)

- **OOM** (container estourou o limite de RAM do perfil): célula marcada `FAILED` com motivo
  explícito, **não é retentada**, e o container é reiniciado antes da próxima célula.
- **Timeout** (`BenchmarkConfig.timeout_seconds`, US-17): célula vira `TIMEOUT`, sem
  retentativa (chamada travada tende a travar de novo).
- **Erro transitório**: até 3 retentativas com backoff exponencial (`2**attempt`).
- **Modelo textual em prompt multimodal**: `SKIPPED` (se o prompt permite) ou `FAILED`.
- **Falha de infraestrutura de um perfil**: as células pendentes daquele perfil são marcadas
  `FAILED` e a execução segue para o próximo perfil — nunca trava o benchmark em `RUNNING`.

---

## 7. Backend (Django)

### Estrutura de pastas

```
Backend/
├── config/                     # Projeto Django (settings, urls, wsgi/asgi)
├── benchmarks/                 # Domínio central
│   ├── models/                 # BenchmarkConfig, Execution, SlmModel, prompts, params, snapshot
│   ├── serializers/  repositories/
│   ├── services/               # BenchmarkExecutor, OllamaService, AnalyticsService, import/export...
│   ├── views/                  # ViewSets (benchmark, execution, configuration, slm_model)
│   └── urls.py
├── hardware_profiles/          # Perfis de hardware + detecção do host
│   └── management/commands/seed_hardware_profiles.py
├── execucao_benchmark/         # Orquestração de containers Docker (ExecutorDeContainer)
├── ollama_metrics/             # Métricas de latência e recursos
├── tests/                      # benchmarks, hardware_profiles, integration (Docker real)
├── Dockerfile  entrypoint.sh  requirements.txt  manage.py  pytest.ini
```

### Configuração (`config/settings.py`)

- **Apps**: `rest_framework`, `drf_spectacular`, `corsheaders` + os 4 apps de domínio.
- **Banco**: SQLite; caminho por `DJANGO_DB_PATH` (volume em produção).
- **Segurança**: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` via ambiente (`.env`).
- **CORS**: `localhost:3000` por padrão + `DJANGO_CORS_ALLOWED_ORIGINS`; header extra
  `ngrok-skip-browser-warning`.
- **OpenAPI**: título *"Edge SLM Benchmark Framework API"*.
- **Parâmetro de domínio**: `MAX_HARDWARE_PROFILES_PER_BENCHMARK = 5` (US-10).
- **Logging**: handler JSON no console.

### Serviços (lógica de negócio)

**`benchmarks/services/`**
- `BenchmarkExecutor` — orquestrador: `prepare_executions()` (monta a matriz),
  `execute_all()` (loop sequencial por perfil), `execute_next()`, `cancel/pause/resume`,
  `get_progress()`, `generate_results()`.
- `OllamaService` — wrapper do SDK Ollama: `generate_response`, `multimodal_chat`,
  `list_models`, `get_model_info`, `pull_model` (stream), `test_connection`.
- `AnalyticsService` — estatística: média, desvio-padrão, IC 95%, p95 de latência, tokens/s,
  taxa de sucesso e qualidade (exact match, contains, Jaccard).
- `ConfigurationExporter` / `ConfigurationImporter` — snapshot JSON/YAML.
- `ConfigurationValidator` — validação completa do benchmark. `ModelFactory` — criação de SLMs.

**`execucao_benchmark/services.py`**
- `ExecutorDeContainer` — ciclo de vida de containers: `iniciar_servico_restrito()` (context
  manager que sobe o container Ollama com `nano_cpus`/`mem_limit` e garante `stop`+`remove`),
  `obter_porta_publicada()`, `verificou_oom()`, `rodar_container()` (variante one-shot).
- `HardwareSimples` (dataclass) e `docker_esta_rodando()` (health check).

**`ollama_metrics/services.py`**
- `registrar_repeticao()` — calcula tokens/s e TTFT e persiste `OllamaMetric`.
- `registrar_amostragem_recursos()` / `medir_recursos_durante()` — amostragem em thread
  paralela (RAM pico, CPU% médio, clock, temperatura, throttling).
- `obter_tamanho_em_disco_do_modelo()` — tamanho do modelo em disco (com cache).

**`hardware_profiles/services.py`**
- `get_host_hardware()` — via `psutil`, retorna vCPUs, RAM total, RAM reservada ao SO (10%,
  mín. 512 MB) e RAM utilizável. Lança `HardwareDetectionError` (HTTP 503) em falha.

### API REST

Base: **`/api/v1/`**. Docs interativas: **`/api/docs/`** (Swagger), **`/api/redoc/`**; schema
em **`/api/schema/`**.

**Hardware Profiles — `/api/v1/hardware-profiles/`**

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/` | Lista perfis (ordem alfabética). |
| POST | `/` | Cria perfil — valida nome (slug único) e vCPUs/RAM contra o host. |
| GET | `/{id}/` | Detalha perfil. |
| PUT/PATCH | `/{id}/` | Edita perfil (revalida capacidade do host). |
| DELETE | `/{id}/?confirm=true` | Exclui (exige `confirm=true`; não apaga histórico). |
| GET | `/host-info/` | Detecta hardware real do host (vCPUs, RAM total/utilizável). |

**Benchmarks — `/api/v1/benchmarks/`** (router DRF: `benchmarks`, `modelos`, `execucoes`, `configuracoes`)

| Método | Rota | Descrição |
|--------|------|-----------|
| GET/POST | `benchmarks/` | Lista / cria configuração de benchmark. |
| GET/PUT/PATCH/DELETE | `benchmarks/{id}/` | CRUD da configuração. |
| POST | `benchmarks/{id}/executar/` | **Inicia a execução** (sequencial). 400 sem perfil, 409 já rodando, 503 Docker indisponível. |
| GET | `benchmarks/{id}/progresso/` | Progresso (percentual e contagem por status). |
| GET | `benchmarks/{id}/resultados/` | Estatísticas agregadas. |
| GET + CRUD | `modelos/` | Modelos SLM. |
| GET | `execucoes/?benchmark={id}` | Células individuais (com o perfil sob o qual rodaram). |
| POST | `execucoes/{id}/cancelar/` | Cancela uma célula PENDING/RUNNING. |
| GET | `configuracoes/{id}/` | Snapshot de configuração. |
| POST | `configuracoes/exportar/` | Exporta configuração (JSON/YAML). |

> **`ollama_metrics` e `execucao_benchmark`** não expõem rotas em `config/urls.py` — seus
> ViewSets/serviços são usados **internamente** pelo fluxo de execução. As métricas são
> consultadas indiretamente (campo `metrics` das `Execution`) ou pelo admin.

### Testes

`tests/benchmarks/` (API, executor, serviços, analytics), `tests/hardware_profiles/`
(models, serializers, services, views) e `tests/integration/test_docker_real.py`.
Rodar: `pytest` (config em `Backend/pytest.ini`).

### Deploy

- `Dockerfile`: `python:3.12-slim`, instala `requirements.txt`, expõe `8000`.
- `entrypoint.sh`: aplica migrations e sobe `gunicorn` com 3 workers.
- `docker-compose.yml`: serviço `edge-slm-backend`, monta `docker.sock` e `~/.ollama`,
  volume `backend_data` para o SQLite.

---

## 8. Frontend (Next.js)

### Estrutura de pastas

```
Frontend/src/
├── app/                            # App Router
│   ├── layout.tsx                  # Layout raiz: sidebar + tema + toaster
│   ├── page.tsx                    # Home (template inicial)
│   ├── hardware/{page, novo, [id]} # Lista, criar, detalhe/editar perfil
│   └── benchmarks/{page, novo, [id]} # Lista, criar, detalhe (executar/progresso/resultados)
├── components/
│   ├── app-sidebar.tsx  theme-provider.tsx  theme-toggle.tsx
│   └── ui/                         # Componentes shadcn/ui
├── hooks/use-mobile.ts
└── lib/{api.ts, utils.ts}
```

### Camada de conexão (`src/lib/api.ts`)

Todo acesso à API passa por `fetchAPI(endpoint, options)`:

- **Base URL**: `https://pointless-upriver-definite.ngrok-free.dev/api/v1` (túnel ngrok fixo
  — recomenda-se mover para `NEXT_PUBLIC_API_URL` em produção).
- Injeta `Content-Type: application/json` e `ngrok-skip-browser-warning: true`.
- Anexa `Authorization: Bearer <token>` se houver `access_token` no `localStorage`
  (preparado para auth futura — o backend ainda não exige auth).
- Lança `APIError` (com `status` e `data`) em erro; retorna `null` em `204 No Content`.

### Telas principais

| Rota | Função |
|------|--------|
| `/` | Home (template inicial do Next.js). |
| `/hardware` | Lista de perfis (grid/lista); `GET /hardware-profiles/`. |
| `/hardware/novo` | Criação de perfil; usa `GET /host-info/` para mostrar limites e `POST /hardware-profiles/`. |
| `/hardware/[id]` | Detalhe/edição/exclusão de perfil. |
| `/benchmarks` | Lista com progresso por card; cruza `modelos`, `hardware-profiles` e `progresso/`. |
| `/benchmarks/novo` | Assistente de criação (modelos, perfis, prompts, parâmetros, N). |
| `/benchmarks/[id]` | Detalhe: configuração, botão **executar**, progresso (polling) e resultados. |

### Padrões de UI

- Componentes shadcn/ui sobre Radix (`components/ui/*`).
- Tailwind CSS v4; utilitário `cn()` (clsx + tailwind-merge).
- Animações com framer-motion; feedback com toasts (sonner) e skeletons.
- Tema claro/escuro (next-themes, escuro por padrão).
- React Compiler habilitado (`next.config.ts`).

### Rodar

```
cd Frontend
npm install
npm run dev      # http://localhost:3000
```

---

## 9. Como as partes se conectam (runtime)

```
+----------------------------------------------------------------------+
|  Host (ex.: instância Oracle Cloud, Docker Engine)                   |
|                                                                      |
|   +--------------------------+        +---------------------------+  |
|   | Container edge-slm-backend|       | Containers Ollama (irmãos,|  |
|   |  gunicorn -> Django       |       | efêmeros, 1 por perfil)   |  |
|   +-----------+--------------+         +------------+-------------+  |
|               | monta                               ^                |
|               v                     cria containers |  HTTP :11434   |
|        /var/run/docker.sock ------------------------>|                |
|               |                     (Docker-outside-of-Docker)       |
|               |                                     |                |
|               |                        monta ~/.ollama (modelos)     |
|               v                                                      |
|        Volume backend_data (SQLite)                                  |
+----------------------------------------------------------------------+
        ^
        | HTTPS (via ngrok) ou IP:8000
        |
   Frontend (Vercel / local)
```

1. **Frontend → Backend** — `fetchAPI()` chama `.../api/v1/...`. Em dev/demo, via túnel ngrok
   (header `ngrok-skip-browser-warning`); em produção, IP/hostname direto. CORS controla as
   origens permitidas.
2. **Backend → Docker** — o `ExecutorDeContainer` (SDK `docker`) usa o socket montado para
   subir containers `ollama/ollama` com `nano_cpus`/`mem_limit` do perfil da célula.
3. **HOME / modelos** — o `HOME` do container backend é fixado para casar com o bind mount de
   `~/.ollama` do host, de modo que os containers irmãos montem o **mesmo** diretório de
   modelos já baixados.
4. **Backend → Ollama** — descobre a porta publicada do container e faz inferência HTTP na
   `:11434` via `OllamaService`.
5. **Backend → Host** — `psutil` lê vCPUs/RAM (validação de perfil) e amostra
   CPU/RAM/clock/temperatura durante a inferência.
6. **Backend → SQLite** — persistência de configuração, células e métricas.

---

## 10. Setup e execução

### Pré-requisitos

- **Docker** e **Docker Compose** (obrigatório — a execução depende de criar containers no host).
- **Ollama** com ao menos um modelo baixado no host (ex.: `ollama pull llama3`).
- Para dev sem Docker no backend: **Python 3.12** e **Node.js** (≥ 20).

### Variáveis de ambiente (`.env`)

Copie `.env.example` para `.env` e preencha:

| Variável | Descrição |
|----------|-----------|
| `DJANGO_SECRET_KEY` | Chave secreta. Gere com `python -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| `DJANGO_DEBUG` | `False` em produção. |
| `DJANGO_ALLOWED_HOSTS` | IP/hostname do backend (separados por vírgula). |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Origem(ns) do frontend, sem barra final. |
| `OLLAMA_MODELS_DIR` | Caminho **no host** dos modelos Ollama (deve existir antes do `up`). |
| `DOCKER_HOME` | `HOME` dentro dos containers; deve casar com o bind mount de `~/.ollama`. |

> **Por que `HOME`/`OLLAMA_MODELS_DIR` importam**: o backend resolve `~/.ollama`
> (`os.path.expanduser`) para montar o mesmo diretório de modelos nos containers irmãos. Se o
> `HOME` não bater com o bind mount, os irmãos montam um diretório vazio e a inferência falha.

### Rodar via Docker Compose (recomendado)

```
cp .env.example .env            # e edite os valores
mkdir -p /home/ubuntu/.ollama   # ou o caminho de OLLAMA_MODELS_DIR
docker compose up --build
```

Backend em `http://<host>:8000`. O compose monta `docker.sock`, `${OLLAMA_MODELS_DIR}` e o
volume `backend_data` (SQLite em `/data/db.sqlite3`).

### Rodar em desenvolvimento (backend sem Docker)

```
# Backend
cd Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_hardware_profiles   # (opcional) perfis de exemplo
python manage.py runserver 0.0.0.0:8000

# Frontend (outro terminal)
cd Frontend
npm install
npm run dev    # http://localhost:3000
```

> Ajuste `BASE_URL` em `Frontend/src/lib/api.ts` para `http://localhost:8000/api/v1`. Rodar o
> backend fora do Docker ainda exige um Docker Engine acessível (senão `/executar/` retorna 503).

### Endpoints úteis para verificar

| URL | O que é |
|-----|---------|
| `http://<host>:8000/api/docs/` | Swagger UI. |
| `http://<host>:8000/api/redoc/` | Redoc. |
| `http://<host>:8000/api/schema/` | Schema OpenAPI. |
| `http://<host>:8000/admin/` | Django admin. |
| `.../api/v1/hardware-profiles/host-info/` | Confirma detecção do host. |

---

## 11. Decisões arquiteturais

| Decisão | Motivo |
|---------|--------|
| **Execução estritamente sequencial** (um container restrito por vez) | Dois containers concorrendo pelo host contaminariam as medições de RAM/CPU/latência. O parâmetro `strategy` da API é aceito por compatibilidade, mas ignorado. |
| **Docker-outside-of-Docker** (montar `docker.sock`) | Permite ao backend criar containers com limites reais de cgroup no host, simulando dispositivos de borda. |
| **Métricas desacopladas por `execution_id` (string)** | Evita acoplar `ollama_metrics` à estrutura interna de `benchmarks`; permite cruzar latência × recursos pela mesma chave. |
| **Snapshot de configuração imutável com checksum** | Reprodutibilidade: o resultado sempre pode ser associado à configuração exata que o gerou. |
| **Validação de perfil contra o host real (`psutil`)** | Impede criar um perfil que a máquina não honra; reserva ~10% da RAM (mín. 512 MB) para o SO. |
| **SQLite em volume persistente** | Simplicidade de deploy (single-node); `DJANGO_DB_PATH` aponta para um volume Docker. |
| **Spec-driven development (`specs/`)** | Requisitos versionados como User Stories; o código referencia `US-xx`/`FR-xxx` nos comentários. |

---

## 12. Observabilidade e troubleshooting

### Observabilidade

Logging estruturado em **JSON** (`python-json-logger`) para os loggers `hardware_profiles`,
`benchmarks` e `execucao_benchmark`. Eventos de CRUD de perfil e início/fim de container
carregam campos estruturados (`operation`, `result`, `container_id`, etc.) para auditar —
entre outras coisas — que **nunca houve sobreposição** entre containers restritos (correlação
por `container_id` entre os logs de início e encerramento).

### Troubleshooting

| Sintoma | Causa provável / ação |
|---------|-----------------------|
| `/executar/` retorna **503** | Docker não acessível ao backend (`docker_esta_rodando()` falhou). Verifique o socket montado. |
| Células falham com **"modelo não encontrado" (404)** | Modelo ausente em `~/.ollama` do host ou bind mount/`HOME` não casam. `ollama pull <modelo>` e confira `OLLAMA_MODELS_DIR`/`DOCKER_HOME`. |
| **CORS bloqueado** no navegador | Adicione a origem do frontend em `DJANGO_CORS_ALLOWED_ORIGINS`. |
| Células com status **TIMEOUT** | Aumente `timeout_seconds` na configuração do benchmark. |
| Muitas células **FAILED por OOM** | Perfil com RAM insuficiente para o modelo; aumente a RAM do perfil ou use modelo menor. |

---

> **Notas de manutenção observadas no código** (candidatos a revisão):
> 1. `BenchmarkConfig.clean()` declara um `models.PositiveIntegerField(...)` como variável
>    local dentro do método — código morto/confuso (o campo real vem da migration `0006`).
> 2. `Frontend/src/lib/api.ts` tem a URL do backend hardcoded (túnel ngrok) — mover para
>    `NEXT_PUBLIC_API_URL`.
> 3. Os apps `ollama_metrics` e `execucao_benchmark` têm ViewSets que não estão registrados
>    em `config/urls.py` (uso apenas interno) — confirmar se é intencional.
