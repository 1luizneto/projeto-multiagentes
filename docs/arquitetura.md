# Arquitetura & Domínios

Este documento descreve os **domínios arquiteturais** do sistema, como cada um se liga aos
outros, o fluxo de execução de um benchmark e as decisões estruturais mais importantes.

---

## 1. Visão de camadas

```mermaid
flowchart TB
    subgraph client["Camada de Apresentação"]
        FE["Frontend — Next.js 16 / React 19<br/>Dashboard (App Router)"]
    end

    subgraph api["Camada de API (Backend Django)"]
        direction TB
        VIEWS["Views / ViewSets (DRF)<br/>REST /api/v1 + Swagger/Redoc"]
        SERIALIZERS["Serializers"]
        SERVICES["Serviços de domínio<br/>(orquestração, analytics, docker, métricas)"]
        MODELS["Models / ORM"]
    end

    subgraph infra["Camada de Infraestrutura (host)"]
        DOCKER["Docker Engine (docker.sock)"]
        OLLAMA["Containers Ollama restritos<br/>(1 por perfil, sequencial)"]
        DB[("SQLite")]
        HOST["Host — psutil<br/>(CPU/RAM/temperatura)"]
    end

    FE -->|HTTP/JSON| VIEWS
    VIEWS --> SERIALIZERS --> MODELS
    VIEWS --> SERVICES
    SERVICES --> MODELS
    SERVICES -->|SDK docker| DOCKER
    DOCKER --> OLLAMA
    SERVICES -->|HTTP :11434| OLLAMA
    SERVICES -->|amostragem| HOST
    MODELS --> DB
```

O backend segue uma organização em **camadas** dentro de cada app Django:
`views → serializers → services → models`. A lógica de negócio pesada (orquestração,
Docker, coleta de métricas, estatística) vive em **serviços**, mantendo as views finas.

---

## 2. Mapa de domínios e suas ligações

O backend é dividido em **4 domínios** (apps Django), cada um com uma responsabilidade
clara. O diagrama abaixo é o "desenho dos domínios arquiteturais" com as ligações entre eles.

```mermaid
flowchart TB
    subgraph HW["🖥️ hardware_profiles"]
        direction TB
        HWtext["Perfis de hardware (vCPUs/RAM)<br/>validados contra o host real (psutil)"]
    end

    subgraph BM["📊 benchmarks — domínio central"]
        direction TB
        BMtext["Configuração de benchmark, modelos SLM,<br/>prompts, parâmetros, Execution (células),<br/>orquestração + analytics"]
    end

    subgraph EX["🐳 execucao_benchmark"]
        direction TB
        EXtext["Ciclo de vida dos containers Docker<br/>restritos por perfil + ExecutionLog"]
    end

    subgraph OM["📈 ollama_metrics"]
        direction TB
        OMtext["Métricas por repetição:<br/>latência/throughput (OllamaMetric)<br/>+ recursos/throttling (ResourceUsageSample)"]
    end

    BM -->|"M2M: benchmark associa perfis<br/>(1–5, obrigatório)"| HW
    BM -->|"chama para subir container<br/>restrito ao perfil da célula"| EX
    BM -->|"registra latência e recursos<br/>de cada repetição"| OM
    EX -->|"ExecutionLog referencia<br/>o perfil (FK, SET_NULL)"| HW
    OM -->|"OllamaMetric referencia<br/>ExecutionLog (FK opcional)"| EX
    OM -.->|"correlaciona por execution_id<br/>(string, acoplamento fraco)"| BM

    classDef central fill:#2563eb,stroke:#1e40af,color:#fff
    class BM central
```

### 2.1 Responsabilidade de cada domínio

| Domínio (app) | Responsabilidade | Depende de |
|---------------|------------------|------------|
| **`hardware_profiles`** | CRUD de perfis de hardware (vCPUs/RAM); detecta a capacidade real do host (`psutil`) e valida que o perfil cabe nela. É o vocabulário de "limites de borda" do sistema. | — (base) |
| **`benchmarks`** | **Domínio central.** Configuração do benchmark (modelos SLM, prompts texto/multimodais, parâmetros de geração, N repetições), a matriz de `Execution` (células) e a orquestração (`BenchmarkExecutor`) + estatística (`AnalyticsService`). | `hardware_profiles`, `execucao_benchmark`, `ollama_metrics` |
| **`execucao_benchmark`** | Ciclo de vida de **containers Docker** restritos por CPU/RAM (`ExecutorDeContainer`) e o registro `ExecutionLog` (container, OOM, limite de cgroup, logs). Isola o "como restringir hardware" do resto. | `hardware_profiles` |
| **`ollama_metrics`** | Coleta e persiste métricas **por repetição**: `OllamaMetric` (tokens/s, TTFT, durações brutas do Ollama) e `ResourceUsageSample` (pico de RAM, CPU% médio, clock, temperatura, throttling térmico). | `execucao_benchmark` |

### 2.2 Natureza das ligações

- **`benchmarks → hardware_profiles`** — ligação forte por ORM: `BenchmarkConfig` tem um
  `ManyToManyField` para `HardwareProfile` (1 a 5 perfis, obrigatório desde a US-10). Cada
  `Execution` também aponta o perfil sob o qual rodou (`ForeignKey`, `SET_NULL`).
- **`benchmarks → execucao_benchmark`** — ligação por chamada de serviço: o
  `BenchmarkExecutor` importa `ExecutorDeContainer`/`HardwareSimples`/`docker_esta_rodando`
  para subir o container restrito de cada perfil.
- **`benchmarks → ollama_metrics`** — ligação por chamada de serviço: após cada inferência,
  o executor chama `registrar_repeticao(...)` e `registrar_amostragem_recursos(...)`.
- **`execucao_benchmark → hardware_profiles`** — `ExecutionLog.profile` é um `ForeignKey`
  para `HardwareProfile` (`SET_NULL`: apagar um perfil não apaga o histórico de execução).
- **`ollama_metrics → execucao_benchmark`** — `OllamaMetric.execution_log` é um `ForeignKey`
  opcional para `ExecutionLog`.
- **`ollama_metrics ⇢ benchmarks` (acoplamento fraco intencional)** — as métricas guardam o
  id da `Execution` como **string** (`execution_id`), não como FK, para **não acoplar** o app
  de métricas à estrutura interna do app `benchmarks`. Isso permite cruzar latência × consumo
  de recursos pela mesma chave (célula = modelo+prompt, repetição = `attempt_number`).

---

## 3. Modelo de dados (entidades e relações)

```mermaid
erDiagram
    HardwareProfile ||--o{ BenchmarkConfig : "M2M (1-5)"
    HardwareProfile ||--o{ Execution : "FK SET_NULL"
    HardwareProfile ||--o{ ExecutionLog : "FK SET_NULL"

    BenchmarkConfig ||--o{ SlmModel : "M2M (1-3)"
    BenchmarkConfig ||--|| GenerationParameters : "OneToOne"
    BenchmarkConfig ||--o| BenchmarkConfiguration : "snapshot imutável"
    BenchmarkConfig ||--o{ TextPrompt : "FK"
    BenchmarkConfig ||--o{ Execution : "FK CASCADE"

    Execution }o--|| SlmModel : "FK PROTECT"
    Execution }o--|| TextPrompt : "FK"
    TextPrompt ||--o| MultimodalPrompt : "herança (texto+imagem)"

    ExecutionLog ||--o{ OllamaMetric : "FK opcional"
    ExecutionLog ||--o{ ResourceUsageSample : "por execution_id (string)"

    HardwareProfile {
        string name "slug único"
        int vcpus
        int ram_mb
    }
    BenchmarkConfig {
        uuid id
        string name
        int number_of_executions "N"
        int timeout_seconds
        string status "DRAFT/READY/RUNNING/COMPLETED/CANCELLED"
    }
    Execution {
        uuid id
        int attempt_number
        float response_time
        int generated_tokens
        json metrics
        string status "PENDING/RUNNING/COMPLETED/FAILED/TIMEOUT/SKIPPED/CANCELLED"
    }
    OllamaMetric {
        string model_name
        int repetition_number
        float tokens_per_second
        float ttft_ms
    }
    ResourceUsageSample {
        float peak_ram_mb
        float avg_cpu_percent
        float max_temperature_celsius
        bool throttling_suspected
    }
```

**Conceitos-chave:**

- **Célula (`Execution`)** — uma combinação única de `perfil × modelo × prompt × tentativa`.
  A matriz completa de um benchmark é `perfis × modelos × prompts × N` células.
- **Snapshot imutável (`BenchmarkConfiguration`)** — value object com `checksum` SHA-256 do
  `full_config`; recusa alteração após persistir. Garante reprodutibilidade da configuração
  usada numa execução, exportável em JSON/YAML.
- **`GenerationParameters`** — temperatura, seed, `num_ctx`, `top_k`/`top_p`, etc., traduzidos
  para o payload de `options` do Ollama. Por padrão `fixed_for_all` (mesmos parâmetros para
  todos os modelos), garantindo comparação justa.

---

## 4. Fluxo de execução de um benchmark

Este é o caminho crítico que amarra os quatro domínios. Ele é **estritamente sequencial**:
nunca há dois containers restritos rodando ao mesmo tempo no host (decisão da US-10/US-11b —
paralelizar falsearia a medição de recursos).

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant V as BenchmarkViewSet
    participant EXe as BenchmarkExecutor<br/>(benchmarks)
    participant EC as ExecutorDeContainer<br/>(execucao_benchmark)
    participant C as Container Ollama<br/>(restrito ao perfil)
    participant OS as OllamaService
    participant M as ollama_metrics

    FE->>V: POST /benchmarks/{id}/executar/
    V->>EXe: execute_all(benchmark)
    EXe->>EXe: valida perfis (1-5) e docker_esta_rodando()
    EXe->>EXe: prepare_executions() → cria matriz de Execution (PENDING)
    Note over EXe: status = RUNNING

    loop para cada PERFIL de hardware
        EXe->>EC: iniciar_servico_restrito(imagem=ollama/ollama,<br/>nano_cpus, mem_limit)
        EC->>C: docker run (limites de cgroup aplicados)
        EXe->>OS: _wait_for_service_ready()
        loop para cada CÉLULA do perfil (modelo × prompt × N)
            EXe->>OS: generate_response() / multimodal_chat()
            OS->>C: HTTP POST :11434/api/generate
            C-->>OS: resposta + durações
            EXe->>M: registrar_amostragem_recursos() (RAM/CPU/temp)
            EXe->>M: registrar_repeticao() (tokens/s, TTFT)
            EXe->>EXe: analisa qualidade + salva Execution (COMPLETED/FAILED/TIMEOUT)
            alt OOM ou TIMEOUT
                Note over EXe,C: reinicia o container antes da próxima célula
            end
        end
        EC->>C: stop + remove (finally)
    end
    Note over EXe: status = COMPLETED
    EXe-->>V: progresso
    V-->>FE: 200 + progresso
    FE->>V: GET /benchmarks/{id}/progresso/ (polling)
    FE->>V: GET /execucoes/?benchmark={id} (células detalhadas)
```

### Tratamento de falhas (US-12)

- **OOM** (o container estourou o limite de RAM do perfil): a célula é marcada `FAILED` com
  motivo explícito, **não é retentada**, e o container é reiniciado antes da próxima célula.
- **Timeout** (`BenchmarkConfig.timeout_seconds`, US-17): a célula vira `TIMEOUT`, sem
  retentativa (uma chamada travada tende a travar de novo).
- **Erro transitório**: até 3 retentativas com backoff exponencial (`2**attempt`).
- **Modelo textual em prompt multimodal**: `SKIPPED` (se o prompt permite) ou `FAILED`.
- **Falha de infraestrutura de um perfil**: as células pendentes daquele perfil são marcadas
  `FAILED` e a execução segue para o próximo perfil — nunca trava o benchmark em `RUNNING`.

---

## 5. Como as partes se conectam (runtime)

```mermaid
flowchart LR
    subgraph host["Máquina host (ex.: instância Oracle Cloud)"]
        subgraph becont["Container edge-slm-backend"]
            GUNI["gunicorn → Django ASGI/WSGI"]
        end
        SOCK[["/var/run/docker.sock"]]
        MODELS[["~/.ollama (modelos)"]]
        subgraph sib["Containers Ollama (irmãos, efêmeros)"]
            O1["ollama/ollama<br/>4 vCPU / 2GB"]
        end
    end

    FE["Frontend (Vercel/local)"] -->|"HTTPS via ngrok<br/>ou IP:8000"| GUNI
    GUNI -->|monta| SOCK
    SOCK -->|"cria containers irmãos<br/>(Docker-outside-of-Docker)"| sib
    O1 -.monta.- MODELS
    GUNI -->|"HTTP localhost:porta"| O1
```

Pontos importantes de conexão:

- **Frontend → Backend**: chamadas REST em `https://<host>/api/v1` (hoje o frontend aponta
  para uma URL ngrok fixa em `Frontend/src/lib/api.ts`). CORS liberado por
  `DJANGO_CORS_ALLOWED_ORIGINS`; header `ngrok-skip-browser-warning` para o túnel free.
- **Backend → Docker**: o container do backend monta `/var/run/docker.sock` do host
  (**Docker-outside-of-Docker**) para criar containers Ollama "irmãos" com limites de cgroup.
- **HOME / modelos**: o `HOME` do container backend é fixado para bater com o bind mount de
  `~/.ollama` do host, de modo que os containers Ollama irmãos montem o **mesmo** diretório
  de modelos já baixados (ver comentários em `docker-compose.yml`).
- **Backend → Ollama**: o executor descobre a porta publicada do container irmão e fala HTTP
  na `:11434` via `OllamaService` (SDK `ollama` sobre `httpx`).

---

## 6. Decisões arquiteturais relevantes

| Decisão | Motivo |
|---------|--------|
| **Execução estritamente sequencial** (um container restrito por vez) | Dois containers concorrendo pelo host contaminariam as medições de RAM/CPU/latência. O parâmetro `strategy` da API é aceito por compatibilidade, mas ignorado. |
| **Docker-outside-of-Docker** (montar `docker.sock`) | Permite ao backend criar containers com limites reais de cgroup no host, simulando dispositivos de borda. |
| **Métricas desacopladas por `execution_id` (string)** | Evita acoplar `ollama_metrics` à estrutura interna de `benchmarks`; permite cruzar latência × recursos pela mesma chave. |
| **Snapshot de configuração imutável com checksum** | Reprodutibilidade: garante que o resultado sempre possa ser associado à configuração exata que o gerou. |
| **Snapshot de ambiente por rodada, incluindo os parâmetros de geração** (RNF-02) | Um benchmark pode ser editado entre rodadas e `GenerationParameters` não tem histórico; sem copiar o que valia em cada rodada, duas rodadas pareceriam ter a mesma configuração mesmo depois de editadas. É o que permite à verificação de reprodutibilidade recusar comparações inválidas. |
| **Overhead do orquestrador medido à parte do container do modelo** (RNF-01) | Torna verificável que as métricas do modelo não estão contaminadas pelo custo da própria ferramenta; o processo orquestrador é amostrado na mesma janela da inferência. |
| **Validação de perfil contra o host real (`psutil`)** | Impede criar um perfil que a máquina não consegue honrar; reserva ~10% da RAM (mín. 512 MB) para o SO. |
| **SQLite em volume persistente** | Simplicidade de deploy (single-node); o `DJANGO_DB_PATH` aponta para um volume Docker. |
| **Spec-driven development (`specs/`)** | Requisitos versionados como User Stories; o código referencia `US-xx`/`FR-xxx` diretamente nos comentários. |

---

## 7. Observabilidade

Logging estruturado em **JSON** (`python-json-logger`) para os loggers `hardware_profiles`,
`benchmarks` e `execucao_benchmark`. Eventos de criação/edição/exclusão de perfil e
início/fim de container carregam campos estruturados (`operation`, `result`, `container_id`,
etc.) para auditar — entre outras coisas — que **nunca houve sobreposição** entre containers
restritos (correlação por `container_id` entre os logs de início e encerramento).
