# Setup & Conexão entre as partes

Como rodar o projeto (local e via Docker), configurar as variáveis de ambiente e entender
como frontend, backend, Docker e Ollama se conectam em runtime.

---

## 1. Pré-requisitos

- **Docker** e **Docker Compose** (obrigatório — a execução de benchmarks depende de criar
  containers restritos no host).
- **Ollama** com pelo menos um modelo baixado no host (ex.: `ollama pull llama3`), pois os
  containers restritos reaproveitam o diretório de modelos do host (`~/.ollama`).
- Para desenvolvimento sem Docker: **Python 3.12** e **Node.js** (≥ 20).

---

## 2. Variáveis de ambiente (`.env`)

Copie `.env.example` para `.env` e preencha:

| Variável | Descrição |
|----------|-----------|
| `DJANGO_SECRET_KEY` | Chave secreta do Django. Gere com `python -c "import secrets; print(secrets.token_urlsafe(50))"`. |
| `DJANGO_DEBUG` | `False` em produção. |
| `DJANGO_ALLOWED_HOSTS` | IP/hostname do backend (separados por vírgula). |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Origem(ns) do frontend, sem barra final (ex.: `http://<ip>:3000`). |
| `OLLAMA_MODELS_DIR` | Caminho **no host** dos modelos Ollama já baixados (deve existir antes do `up`). |
| `DOCKER_HOME` | `HOME` usado dentro dos containers; deve casar com o bind mount de `~/.ollama`. |

> **Por que `HOME`/`OLLAMA_MODELS_DIR` importam**: o backend resolve `~/.ollama`
> (`os.path.expanduser`) para montar o **mesmo** diretório de modelos nos containers Ollama
> irmãos que ele cria. Se o `HOME` do container backend não bater com o bind mount, os
> containers irmãos montam um diretório vazio e a inferência falha. Ver comentários em
> `docker-compose.yml`.

---

## 3. Rodar via Docker Compose (recomendado)

```bash
cp .env.example .env        # e edite os valores
mkdir -p /home/ubuntu/.ollama   # ou o caminho de OLLAMA_MODELS_DIR

docker compose up --build
```

O serviço `edge-slm-backend` sobe em `http://<host>:8000`. O `entrypoint.sh` aplica as
migrations e inicia o `gunicorn` (3 workers). O compose monta:

- `/var/run/docker.sock` → permite ao backend criar containers Ollama irmãos.
- `${OLLAMA_MODELS_DIR}` → `${DOCKER_HOME}/.ollama` → modelos compartilhados.
- volume `backend_data` → `/data` (SQLite persistente em `/data/db.sqlite3`).

---

## 4. Rodar em desenvolvimento (sem Docker para o backend)

```bash
# Backend
cd Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_hardware_profiles   # (opcional) perfis de exemplo
python manage.py runserver 0.0.0.0:8000
```

```bash
# Frontend (noutro terminal)
cd Frontend
npm install
npm run dev    # http://localhost:3000
```

> Para o frontend falar com o backend local, ajuste `BASE_URL` em `Frontend/src/lib/api.ts`
> para `http://localhost:8000/api/v1`. A origem `http://localhost:3000` já está liberada no
> CORS por padrão.
>
> **Atenção**: rodar o backend fora do Docker ainda exige um **Docker Engine acessível** na
> máquina (o executor precisa criar containers restritos). Sem Docker, o endpoint
> `/executar/` retorna `503`.

---

## 5. Como as partes se conectam

```mermaid
flowchart TB
    subgraph dev["Cliente"]
        FE["Frontend :3000"]
    end
    subgraph host["Host (Docker Engine)"]
        BE["Backend :8000<br/>(gunicorn)"]
        SOCK[["docker.sock"]]
        OLL["Container Ollama restrito<br/>(efêmero, por perfil)"]
        VOL[("Volume backend_data<br/>SQLite")]
        MODELS[["~/.ollama (modelos)"]]
    end

    FE -->|"REST /api/v1 (HTTP/JSON, CORS)"| BE
    BE -->|"grava/lê"| VOL
    BE -->|"SDK docker via socket"| SOCK
    SOCK -->|"cria/remove"| OLL
    OLL -.->|"monta"| MODELS
    BE -->|"HTTP :11434 (localhost:porta publicada)"| OLL
    BE -->|"psutil"| host
```

1. **Frontend → Backend** — `fetchAPI()` chama `.../api/v1/...`. Em dev/demo, via túnel
   ngrok (com header `ngrok-skip-browser-warning`); em produção, IP/hostname direto. O CORS
   controla quais origens podem chamar.
2. **Backend → Docker** — o `ExecutorDeContainer` (SDK `docker`) usa o socket montado para
   subir containers `ollama/ollama` com `nano_cpus`/`mem_limit` do perfil da célula.
3. **Backend → Ollama** — descobre a porta publicada do container e faz inferência HTTP na
   `:11434` via `OllamaService`.
4. **Backend → Host** — `psutil` lê vCPUs/RAM (validação de perfil) e amostra
   CPU/RAM/clock/temperatura durante a inferência.
5. **Backend → SQLite** — persistência da configuração, células e métricas.

---

## 6. Endpoints úteis para verificar

| URL | O que é |
|-----|---------|
| `http://<host>:8000/api/docs/` | Swagger UI (explorar/testar a API). |
| `http://<host>:8000/api/redoc/` | Documentação Redoc. |
| `http://<host>:8000/api/schema/` | Schema OpenAPI (YAML). |
| `http://<host>:8000/admin/` | Django admin. |
| `http://<host>:8000/api/v1/hardware-profiles/host-info/` | Confirma detecção do host. |

---

## 7. Checklist de troubleshooting

- **`/executar/` retorna 503** → Docker não está acessível ao backend (`docker_esta_rodando()`
  falhou). Verifique o socket montado.
- **Células falham com "modelo não encontrado" (404)** → o modelo não está em `~/.ollama` do
  host ou o bind mount/`HOME` não casam. Rode `ollama pull <modelo>` no host e confira
  `OLLAMA_MODELS_DIR`/`DOCKER_HOME`.
- **CORS bloqueado no navegador** → adicione a origem do frontend em
  `DJANGO_CORS_ALLOWED_ORIGINS`.
- **Células com status TIMEOUT** → aumente `timeout_seconds` na configuração do benchmark
  (modelo grande em perfil restrito pode demorar).
- **Muitas células FAILED por OOM** → o perfil tem RAM insuficiente para o modelo; aumente a
  RAM do perfil ou use um modelo menor.
