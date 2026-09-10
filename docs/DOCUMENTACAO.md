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

Além do fluxo de benchmark, o dashboard permite **gerenciar modelos** (buscar no catálogo
público do Ollama, instalar e remover) e **comparar** dois benchmarks com exportação em PDF.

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
   (no compose)                                       |
                          SDK Docker (docker.sock)    |    ORM
                                   |                  |
              +--------------------+------------+      v
              v                                 v  +-----------+
   +------------------------+     +----------------------+  |  SQLite   |
   | ollama-<perfil>        |     | ollama-images-manager|  | db.sqlite3|
   | (benchmark, efêmero,   |     | (sob demanda:        |  +-----------+
   |  por perfil, :11434)   |     |  pull/remover)       |
   +-----------+------------+     +----------+-----------+
               |  montam o mesmo volume nomeado          |
               +---------> ollama_models  <--------------+
             (rede compartilhada edge-net; acesso por nome)
```

Os containers Ollama (benchmark **e** o gerenciador de modelos) são **irmãos** do backend,
criados via `docker.sock`, na **rede `edge-net`** e montando o **volume nomeado
`ollama_models`** — assim compartilham os modelos e são alcançados **pelo nome do container**
(sem porta publicada no host).

### Estrutura de pastas (raiz)

```
edge-computing-llm/
├── Backend/            # API Django + orquestração de benchmarks
├── Frontend/           # Dashboard Next.js (também sobe no compose)
├── openspec/           # Specs vivas (spec-driven): changes/ (propostas) e specs/ (consolidadas)
├── docker-compose.yml  # Sobe frontend + backend; rede edge-net + volumes nomeados
├── .env.example        # Modelo de variáveis de ambiente
├── Makefile            # Atalhos (up, front, front-dev, back, setup, ...)
└── docs/               # Documentação
```

> **Sobre `openspec/`**: o projeto segue *spec-driven development*. As propostas de mudança
> ficam em `openspec/changes/<nome>/` (com `proposal.md`, `design.md`, `specs/` delta e
> `tasks.md`); ao arquivar, os requisitos são consolidados em `openspec/specs/<capability>/spec.md`.
> São a fonte de verdade dos requisitos, referenciados no código como `US-01`, `FR-002`, etc.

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
| beautifulsoup4 | 4.12.3 | Parse do HTML do catálogo público do Ollama (busca de modelos). |
| pytest / pytest-django | 8.4.0 / 4.11.1 | Testes (unitários, de API e de integração com Docker real). |
| SQLite | — | Banco de dados (arquivo `db.sqlite3` em volume persistente). É a **fonte de verdade** da listagem de modelos. |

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
| jspdf + jspdf-autotable | 4.2.1 / 5.0.8 | Geração client-side do PDF da matriz comparativa (tela Comparar). |
| ESLint | ^9 | Linting (`eslint-config-next`). |

### Infraestrutura e ferramentas

| Tecnologia | Papel |
|-----------|-------|
| Docker / Docker Compose | Sobe `frontend` + `backend` e dá ao backend acesso ao Docker do host (Docker-outside-of-Docker). Declara a rede `edge-net` e o volume nomeado `ollama_models`. |
| Ollama (`ollama/ollama`) | Runtime de inferência dos SLMs (roda em cada container de benchmark restrito) **e** gerenciador de modelos `ollama-images-manager` (sob demanda, para pull/remover no volume compartilhado). |
| ngrok | Túnel HTTPS opcional para expor o backend ao frontend em dev/demo (`make front-dev`). |
| Oracle Cloud (VPS) | Host de deploy referenciado no `.env.example`. |
| Git / GitHub | Versionamento; histórico organizado por User Story / PRs. |

### Integrações externas

- **Ollama API** (`http://<container>:11434`) — inferência de texto (`/api/generate`) e
  multimodal (`/api/chat`), listagem (`/api/tags`) e metadados (`/api/show`).
- **Docker Engine API** (via `/var/run/docker.sock`) — criação, inspeção e remoção de
  containers com limites de cgroup (na rede `edge-net`, montando o volume `ollama_models`),
  leitura de estado de OOM. A inferência é alcançada pelo **nome do container** na rede.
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
| `BenchmarkConfig` | PK UUID, `name`, `number_of_executions` (N — **ímpar, 5 a 21**; validado no formulário), `timeout_seconds` (default **300**, coerente com inferência CPU-only), `status` (DRAFT/READY/RUNNING/COMPLETED/CANCELLED), M2M `slm_models` (1–3) e `hardware_profiles` (1–5), 1:1 `generation_parameters`, `snapshot`. |
| `SlmModel` | `name`, `tag`, `exact_version`, `family`, `size`, `model_type` (TEXT/MULTIMODAL/VISION_LANGUAGE), `is_downloaded`. Metadados do catálogo persistidos ao instalar: `description`, `capabilities` (lista real da variante, via `ollama show`), `catalog_sizes` (tamanhos da família). |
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
   |                              | _ensure_models_available(): garante que os modelos
   |                              |   do benchmark estão baixados (senão sobe o
   |                              |   ollama-images-manager sob demanda e faz pull)
   |                              | prepare_executions() -> cria matriz Execution (PENDING)
   |                              | status = RUNNING                    |
   |                              |                                     |
   |                        [ para cada PERFIL de hardware ]            |
   |                              | iniciar_servico_restrito(name=ollama-<perfil>,
   |                              |    network=edge-net, volume=ollama_models)
   |                              |------------------------------------>| docker run
   |                              |                                     | (limites cgroup)
   |                              | _wait_for_service_ready()  (por NOME)|
   |                              |                                     |
   |                        [ para cada CÉLULA (modelo × prompt × N) ]  |
   |                              | generate_response()/multimodal_chat |
   |                              |--- http://ollama-<perfil>:11434 --->| (rede edge-net)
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
  explícito, **não é retentada**, e o container é reiniciado antes da próxima célula. A
  verificação de OOM (`verificou_oom`) tolera o container ter **desaparecido** (`NotFound`) —
  nesse caso trata como provável OOM e **não** derruba o perfil inteiro.
- **Timeout** (`BenchmarkConfig.timeout_seconds`, US-17): célula vira `TIMEOUT`, sem
  retentativa (chamada travada tende a travar de novo).
- **Erros de cliente 400/404** (imagem/entrada inválida, ou modelo não encontrado no volume):
  **falha rápido**, sem retentar (retry só reprocessaria e recarregaria um modelo grande à toa).
- **Erro transitório**: até 3 retentativas com backoff exponencial (`2**attempt`).
- **Modelo textual em prompt multimodal**: `SKIPPED` (se o prompt permite) ou `FAILED`
  (`model_type` derivado das capabilities reais da variante).
- **Falha de infraestrutura de um perfil** (container não sobe/não fica pronto): as células
  pendentes daquele perfil são marcadas `FAILED` e a execução segue para o próximo perfil —
  a morte de um container **no meio** de uma célula falha só aquela célula (o container é
  recriado para as demais), nunca trava o benchmark em `RUNNING`.

---

## 7. Backend (Django)

### Estrutura de pastas

```
Backend/
├── config/                     # Projeto Django (settings, urls, wsgi/asgi)
├── benchmarks/                 # Domínio central
│   ├── models/                 # BenchmarkConfig, Execution, SlmModel, prompts, params, snapshot
│   ├── serializers/  repositories/
│   ├── services/               # BenchmarkExecutor, OllamaService, OnDemandModelManager,
│   │                           #   catalog_service, ModelFactory, AnalyticsService, import/export...
│   ├── views/                  # ViewSets (benchmark, execution, configuration, slm_model)
│   ├── management/commands/    # seed_prompts, sync_models, ensure_default_model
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
- **Ollama/containers**: `OLLAMA_MANAGER_URL` (descoberta do gerenciador de modelos),
  `BENCH_NETWORK` (`edge-net`) e `OLLAMA_MODELS_VOLUME` (`ollama_models`) — usados para os
  containers irmãos compartilharem rede/volume e serem alcançados por nome. Substituem as
  antigas variáveis de contorno de host (`OLLAMA_HOST`/`OLLAMA_CONTAINER_HOST`/
  `OLLAMA_MODELS_DIR`/`DOCKER_HOME`).
- **Logging**: handler JSON no console.

### Serviços (lógica de negócio)

**`benchmarks/services/`**
- `BenchmarkExecutor` — orquestrador: `prepare_executions()` (monta a matriz),
  `_ensure_models_available()` (garante os modelos baixados; sobe o manager sob demanda p/
  pull se faltar), `execute_all()` (loop sequencial por perfil, container `ollama-<perfil>`
  na rede compartilhada, conexão por nome), `execute_next()`, `cancel/pause/resume`,
  `get_progress()`, `generate_results()`.
- `OllamaService` — wrapper do SDK Ollama: `generate_response`, `multimodal_chat`,
  `list_models`, `get_model_info` (show), `verify_model`, `pull_model` (stream, normalizado
  para dict), `delete_model`, `test_connection`.
- `OnDemandModelManager` — sobe o `ollama-images-manager` **sob demanda** (na rede/volume
  compartilhados) só para pull/remover/provisionar, e o derruba ao fim (`up()` context manager).
- `catalog_service` — busca no catálogo público `ollama.com/search` (via `httpx` + BeautifulSoup),
  normaliza para JSON e marca o que já está instalado (cruzando com o SQLite).
- `ModelFactory` — cria/atualiza `SlmModel`. `is_downloaded` é **autoritativo via `verify_model`
  (show)** — não depende do `list_models`, que pode atrasar logo após um pull fresco. Persiste
  capabilities reais da variante (ex.: `gemma3:270m` = text-only, ainda que a família tenha visão).
- `AnalyticsService` — estatística: média, desvio-padrão, IC 95%, p95 de latência, tokens/s,
  taxa de sucesso e qualidade (exact match, contains, Jaccard).
- `ConfigurationExporter` / `ConfigurationImporter` — snapshot JSON/YAML.
- `ConfigurationValidator` — validação completa do benchmark.
- `BenchmarkComparisonService` — comparação de dois benchmarks (usada por `/comparar/`),
  com o campo `favorable` por métrica (nomes de modelo legíveis `name:tag`).

**Management commands (`benchmarks/management/commands/`)**
- `sync_models` — no startup, reconcilia o SQLite com o que **realmente** está no volume
  (fonte da verdade = Ollama): cria o que falta, remove (ou marca `is_downloaded=False`, se
  tiver histórico — `Execution.model` é `PROTECT`) o que não existe mais, e garante o modelo
  padrão. `ensure_default_model` — só o provisionamento do modelo padrão. `seed_prompts` — 3
  prompts de exemplo (biblioteca) com gabarito.

**`execucao_benchmark/services.py`**
- `ExecutorDeContainer` — ciclo de vida de containers: `iniciar_servico_restrito(name, network,
  volumes)` (context manager que sobe o container Ollama com `nano_cpus`/`mem_limit`, nome
  determinístico, na rede compartilhada, e garante `stop`+`remove`; remove container
  remanescente de mesmo nome antes de criar), `verificou_oom()` (tolerante a `NotFound`),
  `obter_porta_publicada()` (legado), `rodar_container()` (variante one-shot).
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
| GET | `benchmarks/{id}/resultados/` | Estatísticas agregadas + células (latência/throughput por célula). |
| GET | `benchmarks/comparar/?benchmark_a=&benchmark_b=` | Compara dois benchmarks (métricas com `favorable`, config_diff). |
| GET | `modelos/` | Lista modelos **instalados** — lê **só do SQLite** (não consulta o daemon). `?all=1` inclui os não instalados. |
| GET | `modelos/buscar/?q=` | Busca no catálogo público do Ollama (proxy + parse → JSON, com `is_installed`). |
| POST | `modelos/baixar/` | **Instala** um modelo (sobe o manager sob demanda, `pull` em stream NDJSON, registra no SQLite). Aceita metadados do catálogo. |
| POST | `modelos/{id}/remover/` | **Remove** (soft): `ollama rm` no volume + `is_downloaded=False` (preserva a linha por `PROTECT`). |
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
- `entrypoint.sh`: `migrate` → `seed_hardware_profiles` → `seed_prompts` → `sync_models`
  (reconciliação/provisionamento, não-fatal) → `gunicorn` (3 workers,
  `--timeout ${GUNICORN_TIMEOUT:-30}`; local usa `0` = sem limite, pois a execução do
  benchmark é síncrona e pode levar minutos).
- `docker-compose.yml`: serviços `backend` e `frontend`; rede `edge-net`; volumes nomeados
  `backend_data` (SQLite) e `ollama_models` (modelos). O backend monta o `docker.sock`
  (Docker-outside-of-Docker). **Não** há serviço Ollama persistente — o `ollama-images-manager`
  e os containers de benchmark são criados sob demanda pelo backend. Limites de recursos
  modestos por serviço (ex.: backend `cpus`/`mem_limit`/`mem_reservation`) deixam a maior
  parte da VM livre para os containers de benchmark.

---

## 8. Frontend (Next.js)

### Estrutura de pastas

```
Frontend/src/
├── app/                            # App Router
│   ├── layout.tsx                  # Layout raiz: providers, sidebar, navbar, tema, toaster
│   │                               #   (server component: lê o cookie sidebar_state p/ persistir o menu)
│   ├── page.tsx                    # Home
│   ├── hardware/{page, novo, [id]} # Lista, criar, detalhe/editar perfil
│   ├── modelos/page.tsx            # Catálogo de modelos: buscar, instalar (variante), remover
│   ├── benchmarks/{page, novo, [id]} # Lista (Execuções), criar, detalhe (executar/progresso/resultados)
│   ├── prompts/{page, novo, [id]}  # Biblioteca de prompts
│   ├── comparar/page.tsx           # Comparar 2 benchmarks + exportar PDF
│   └── resultados/{page, [id]}     # Resultados
├── components/
│   ├── app-sidebar.tsx  app-navbar.tsx  host-monitor.tsx  type-badge.tsx
│   ├── monitor-preference.tsx  theme-provider.tsx  theme-toggle.tsx
│   └── ui/                         # Componentes shadcn/ui (inclui multi-select)
├── hooks/{use-mobile.ts, use-persistent-state.ts}
└── lib/{api.ts, utils.ts, model-utils.ts, export/comparison-pdf.ts, services/model-service.ts}
```

### Camada de conexão (`src/lib/api.ts`)

Todo acesso à API passa por `fetchAPI(endpoint, options)`:

- **Base URL**: `process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1"`. No compose,
  é injetada no build do frontend; em dev via ngrok, use `make front-dev` (define
  `NEXT_PUBLIC_API_URL` para o túnel). Como `NEXT_PUBLIC_*` roda **no navegador**, deve ser uma
  URL alcançável pelo host (não o nome do serviço interno).
- Injeta `Content-Type: application/json` e `ngrok-skip-browser-warning: true`.
- Anexa `Authorization: Bearer <token>` se houver `access_token` no `localStorage`
  (preparado para auth futura — o backend ainda não exige auth).
- Lança `APIError` (com `status` e `data`) em erro; retorna `null` em `204 No Content`.

### Telas principais

| Rota | Função |
|------|--------|
| `/` | Dashboard. |
| `/hardware` | Lista de perfis (grid/lista); `GET /hardware-profiles/`. |
| `/hardware/novo`, `/hardware/[id]` | Criar / detalhe / editar / excluir perfil. |
| `/modelos` | Catálogo: abre listando os **instalados**; busca no `ollama.com`; **Instalar** (dialog para escolher a variante) e **Remover** (modal de confirmação). Badge de tipo Textual/Multimodal. |
| `/benchmarks` | Lista de **Execuções** (progresso por card). |
| `/benchmarks/novo` | Assistente (modelos, perfis, prompts, parâmetros, N ímpar 5–21). Selects de modelo/prompt com badge de tipo. |
| `/benchmarks/[id]` | Detalhe: configuração, **executar**, progresso (polling), resultados (headline de latência/throughput agregado das células). |
| `/prompts`, `/prompts/novo`, `/prompts/[id]` | Biblioteca de prompts. |
| `/comparar` | Compara 2 benchmarks (A/B com modelo + perfil); vencedor em **verde**; botão **Exportar PDF**. |
| `/resultados` | Resultados. |

### Navegação e UI

- **Menu lateral**: ordem `Dashboard · Hardware Profiles · Modelos · Benchmarks`. **Benchmarks**
  é um **grupo pai colapsável** (setinha) que não navega; contém `Execuções` (a página de
  benchmarks), `Prompts`, `Resultados`, `Comparar`. O estado aberto/recolhido do menu
  **persiste** (cookie `sidebar_state`, lido no `layout.tsx`).
- **Monitor no topbar** (`host-monitor`): CPU/RAM totais do host onde o backend roda (via
  `GET /hardware-profiles/host-info/`), no formato `⌁ 8 vCPU | ⌁ 8 GB`. Pode ser ocultado no
  toggle **"EXIBIR MONITOR"** em Configurações (preferência compartilhada via context +
  `localStorage`).
- **Preferências persistidas** (`use-persistent-state`): a escolha de visualização
  **lista/cards** é lembrada por tela.
- **`TypeBadge`** (`type-badge`): badge padrão de tipo Textual/Multimodal, cores marrom
  diferenciadas (âmbar/laranja), usado na tela de Modelos e nos selects.
- Componentes shadcn/ui sobre Radix; Tailwind v4 (`cn()`); framer-motion; toasts (sonner);
  tema claro/escuro (next-themes, escuro por padrão); React Compiler habilitado.

### Rodar

```
make front        # Node, aponta pra API local (.env.local → http://127.0.0.1:8000/api/v1)
make front-dev    # Node, aponta pra API via ngrok (NEXT_PUBLIC_API_URL inline)
# ou, no compose, sobe junto com o backend: make up
```

---

## 9. Como as partes se conectam (runtime)

```
+------------------------------------------------------------------------------+
|  Host / Docker Engine   (rede: edge-net   ·   volume de modelos: ollama_models)|
|                                                                              |
|  +------------------+   +------------------+                                  |
|  | edge-slm-frontend|   | edge-slm-backend |   +---------------------------+  |
|  |  Next.js (:3000) |   | gunicorn->Django |   | ollama-<perfil> (benchmark|  |
|  +------------------+   +---------+--------+    |  efêmero) / ollama-images-|  |
|                                   | monta       | manager (sob demanda)     |  |
|                                   v             +------------+--------------+  |
|                        /var/run/docker.sock ----------------->|  cria/derruba  |
|                                   |         (Docker-outside-of-Docker)         |
|                                   |             ^  http://<nome>:11434         |
|                                   |             |  (por nome na edge-net)      |
|                                   |             +--- montam ollama_models -----+
|                                   v                                            |
|                        Volume backend_data (SQLite)                            |
+------------------------------------------------------------------------------+
        ^
        | HTTP (localhost:8000, ou HTTPS via ngrok em dev)
        |
   Navegador (frontend)
```

1. **Frontend → Backend** — o `fetchAPI()` roda **no navegador** e chama `.../api/v1/...` na URL
   do host (`NEXT_PUBLIC_API_URL`, ex.: `http://localhost:8000/api/v1` ou túnel ngrok). CORS
   controla as origens permitidas.
2. **Backend → Docker** — o `ExecutorDeContainer`/`OnDemandModelManager` (SDK `docker`) usa o
   socket montado para criar containers `ollama/ollama` (benchmark por perfil, ou o gerenciador
   de modelos) com `nano_cpus`/`mem_limit`, **na rede `edge-net`** e montando o volume
   **`ollama_models`**.
3. **Rede/volume compartilhados** — como todos os containers Ollama estão na `edge-net` e
   montam o mesmo `ollama_models`, o backend os alcança **pelo nome** (`http://ollama-<perfil>:11434`)
   e eles enxergam os mesmos modelos — sem porta publicada no host e sem `~/.ollama`/`HOME`.
4. **Modelos (fonte da verdade)** — o `sync_models` (startup) reconcilia o SQLite com o que
   está no volume; instalar/remover (via `ollama-images-manager` sob demanda) atualizam o
   SQLite. As leituras (`GET /modelos/`) vêm só do SQLite.
5. **Backend → Host** — `psutil` lê vCPUs/RAM (validação de perfil + monitor do topbar) e
   amostra CPU/RAM/clock/temperatura durante a inferência.
6. **Backend → SQLite** — persistência de configuração, células, métricas e registro de modelos.

---

## 10. Setup e execução

> Detalhes completos e específicos de macOS em [`docs/setup.md`](./setup.md).

### Pré-requisitos

- **Docker** e **Docker Compose** — só isso. **Não** é preciso instalar Ollama no host: o
  gerenciamento e a inferência de modelos rodam em containers dentro do compose.
- Para dev do frontend sem Docker: **Node.js** (≥ 20). Para o backend sem Docker: **Python 3.12**
  (ainda exige um Docker Engine acessível para criar os containers de benchmark).

### Variáveis de ambiente (`.env`)

Copie `.env.example` para `.env`:

| Variável | Descrição |
|----------|-----------|
| `DJANGO_SECRET_KEY` | Chave secreta. Gere com `python -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| `DJANGO_DEBUG` | `False` em produção. |
| `DJANGO_ALLOWED_HOSTS` | Hosts permitidos (local: `127.0.0.1,localhost,0.0.0.0`). |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Origem(ns) do frontend, sem barra final. |
| `OLLAMA_DEFAULT_MODEL` | Modelo baixado automaticamente no 1º `up` (default `llama3.2:1b`). |
| `OLLAMA_MANAGER_URL` | URL do gerenciador de modelos (compose: `http://ollama-images-manager:11434`). |
| `BENCH_NETWORK` / `OLLAMA_MODELS_VOLUME` | Rede/volume compartilhados (`edge-net` / `ollama_models`). |
| `NEXT_PUBLIC_API_URL` | URL da API alcançável pelo navegador (embutida no build do frontend). |
| `GUNICORN_TIMEOUT` | Timeout do worker (`0` = sem limite; a execução do benchmark é síncrona). |
| `GEMINI_API_KEY` | Chave do LLM-as-judge (US-22), opcional. |

> As antigas variáveis de contorno de host (`OLLAMA_HOST`, `OLLAMA_CONTAINER_HOST`,
> `OLLAMA_MODELS_DIR`, `DOCKER_HOME`) **não são mais necessárias** — os modelos vivem no volume
> nomeado `ollama_models` e os containers se comunicam por nome na rede `edge-net`.

### Rodar via Docker Compose (recomendado)

```
cp .env.example .env     # e revise os valores
docker compose up --build
```

Sobe `frontend` (`http://localhost:3000`) e `backend` (`http://localhost:8000`). No 1º start o
backend aplica migrations, roda os seeds (perfis + prompts de exemplo) e provisiona o
`llama3.2:1b` (via `ollama-images-manager` sob demanda) — **pronto pra usar**. `make up` é o
atalho equivalente.

### Rodar em desenvolvimento (só o frontend, sem Docker)

```
make front        # aponta pra API local (http://127.0.0.1:8000/api/v1)
make front-dev    # aponta pra API via ngrok (NEXT_PUBLIC_API_URL inline)
```

> Rodar o backend fora do Docker (`make back`) ainda exige um Docker Engine acessível — senão
> `/executar/` retorna 503 (não há como criar os containers de benchmark).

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
| **Rede/volume compartilhados + comunicação por nome** | Containers de benchmark e o gerenciador entram na rede `edge-net` e montam o volume `ollama_models`; o backend os alcança por nome (`ollama-<perfil>:11434`). Elimina porta publicada no host e as gambiarras de `host.docker.internal`/bind de `~/.ollama`; funciona igual em Mac/Windows/Linux. |
| **Gerenciador de modelos sob demanda** | O `ollama-images-manager` só sobe para pull/remover/provisionar e é derrubado ao fim — sem um daemon Ollama ocioso persistente. |
| **SQLite como fonte de verdade dos modelos** | `GET /modelos/` lê só do banco (rápido, desacoplado do daemon); instalar/remover e o `sync_models` (startup) reconciliam o banco com o que está no volume. `is_downloaded` é confirmado via `ollama show` (imune ao atraso de indexação do `list`). |
| **Capabilities reais por variante** | O tipo/capabilities do modelo vêm do `ollama show` da variante instalada, não da flag de família do catálogo — evita marcar "visão" numa variante text-only (ex.: `gemma3:270m`). |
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
| Células falham com **"modelo não encontrado" (404)** | Modelo ausente no volume `ollama_models`. Instale pela tela de Modelos; o `sync_models` no startup reconcilia o banco com o volume. |
| Modelo instalado **não aparece** nos instalados | Já corrigido: `is_downloaded` vem do `ollama show` (autoritativo), não do `list` que atrasa após o pull. Reinicie o backend para forçar `sync_models` se necessário. |
| Benchmark **multimodal** com célula "aguardando" | VLM grande em CPU é lento (dezenas de segundos por inferência); use um VLM menor e um perfil com RAM suficiente. Imagem/entrada inválida agora falha rápido (400) em vez de reprocessar. |
| Violação **US-06b** (modelo textual em prompt multimodal) | A variante escolhida é text-only; instale uma variante com visão (ex.: `gemma3:4b`, não `:270m`/`:1b`). |
| **CORS bloqueado** no navegador | Adicione a origem do frontend em `DJANGO_CORS_ALLOWED_ORIGINS`. |
| Células com status **TIMEOUT** | Aumente `timeout_seconds` na configuração do benchmark (default 300s). |
| Muitas células **FAILED por OOM** | Perfil com RAM insuficiente para o modelo; aumente a RAM do perfil ou use modelo menor. |

---

> **Notas de manutenção observadas no código** (candidatos a revisão):
> 1. `BenchmarkConfig.clean()` declara um `models.PositiveIntegerField(...)` como variável
>    local dentro do método — código morto/confuso.
> 2. Os apps `ollama_metrics` e `execucao_benchmark` têm ViewSets que não estão registrados
>    em `config/urls.py` (uso apenas interno) — confirmar se é intencional.
> 3. O endpoint `/benchmarks/{id}/executar/` é **síncrono** (roda a matriz inteira no request,
>    com `GUNICORN_TIMEOUT=0`); o ideal futuro é assíncrono com polling no `/progresso/`.
> 4. O headline de latência/throughput na tela de detalhe é a **média entre células** (o
>    backend agrega latência por célula, sem misturar contextos) — os valores por célula ficam
>    na matriz de resultados.
