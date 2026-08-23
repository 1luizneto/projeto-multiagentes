# Setup & Conexão entre as partes

Como rodar o projeto (stack única via Docker Compose) e entender como frontend, backend,
gerenciador de modelos e containers de benchmark se conectam em runtime.

---

## 1. Pré-requisitos

- **Docker** e **Docker Compose** — só isso. O gerenciamento de modelos roda dentro do
  compose (não é mais preciso instalar Ollama no host).
- Para desenvolvimento sem Docker (opcional): **Python 3.12** e **Node.js ≥ 20**.

---

## 2. Rodar tudo (recomendado)

```bash
cp .env.example .env        # e revise os valores (ver seção 4)
docker compose up --build
```

Isso sobe **três serviços** e deixa o ambiente pronto pra uso:

- `ollama-images-manager` — baixa o modelo inicial (`llama3.2:1b`) num volume compartilhado
  e só fica *healthy* quando o modelo está presente.
- `backend` — aplica migrations, roda os seeds (perfis de hardware + 3 prompts de exemplo
  com gabarito) e sobe a API em `http://localhost:8000`.
- `frontend` — dashboard em `http://localhost:3000`.

> `make setup` cria o `.env` e valida o Docker; `make up` equivale ao `docker compose up`.

Ao terminar, você já tem: modelo baixado, perfis de hardware, prompts de exemplo e o
dashboard no ar — sem passos manuais.

---

## 3. Como as partes se conectam

```mermaid
flowchart TB
    subgraph host["Host (Docker Engine)"]
        FE["frontend :3000"]
        BE["backend :8000 (gunicorn)"]
        MG["ollama-images-manager<br/>(daemon de modelos)"]
        SOCK[["docker.sock"]]
        OLL["ollama-&lt;perfil&gt;<br/>(container de benchmark, efêmero)"]
        VOL[("volume ollama_models")]
        DB[("volume backend_data<br/>SQLite")]
    end

    FE -->|"REST /api/v1 (via navegador → localhost:8000)"| BE
    BE -->|"listar/baixar modelos"| MG
    BE -->|"SDK docker via socket"| SOCK
    SOCK -->|"cria/remove (rede edge-net)"| OLL
    BE -->|"inferência http://ollama-&lt;perfil&gt;:11434"| OLL
    MG -->|"monta rw"| VOL
    OLL -->|"monta rw (mesmos modelos)"| VOL
    BE -->|"grava/lê"| DB
```

1. **Frontend → Backend** — o fetch roda no navegador, então usa a URL do host
   (`NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1`, embutida no build).
2. **Backend → Manager** — lista e baixa modelos no `ollama-images-manager`
   (`OLLAMA_MANAGER_URL`), que persiste tudo no volume `ollama_models`.
3. **Backend → containers de benchmark** — o `ExecutorDeContainer` cria containers
   `ollama-<perfil>` (ex.: `ollama-2cpu-2gb`) na rede `edge-net`, montando o mesmo volume
   de modelos; o backend faz inferência **pelo nome do container** (`:11434`), sem porta
   publicada no host.
4. **Backend → SQLite** — persistência no volume `backend_data`.

---

## 4. Variáveis de ambiente (`.env`)

| Variável | Descrição |
|----------|-----------|
| `DJANGO_SECRET_KEY` | Chave secreta do Django. |
| `DJANGO_DEBUG` | `False` em produção. |
| `DJANGO_ALLOWED_HOSTS` | Hosts permitidos (local: `127.0.0.1,localhost,0.0.0.0`). |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Origem(ns) do frontend, sem barra final. |
| `OLLAMA_DEFAULT_MODEL` | Modelo baixado automaticamente no `up` (default `llama3.2:1b`). |
| `OLLAMA_MANAGER_URL` | URL do gerenciador de modelos (compose: `http://ollama-images-manager:11434`). |
| `BENCH_NETWORK` | Rede compartilhada dos containers de benchmark (`edge-net`). |
| `OLLAMA_MODELS_VOLUME` | Volume compartilhado de modelos (`ollama_models`). |
| `NEXT_PUBLIC_API_URL` | URL da API alcançável pelo navegador (embutida no build do frontend). |
| `GUNICORN_TIMEOUT` | Timeout do worker do gunicorn (`0` = sem limite; execução é síncrona). |
| `GEMINI_API_KEY` | Chave do LLM-as-judge (US-22), opcional. |

---

## 5. Desenvolvimento sem Docker (opcional)

Para rodar o backend nativamente, aponte `OLLAMA_MANAGER_URL=http://localhost:11434` e tenha
um Ollama local com o modelo baixado. A execução de benchmark ainda exige um Docker Engine
acessível (o executor cria os containers restritos).

```bash
cd Backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate && python manage.py seed_hardware_profiles && python manage.py seed_prompts
python manage.py runserver 0.0.0.0:8000
# noutro terminal:
cd Frontend && npm install && npm run dev
```

---

## 6. Endpoints úteis para verificar

| URL | O que é |
|-----|---------|
| `http://localhost:3000` | Dashboard. |
| `http://localhost:8000/api/docs/` | Swagger UI. |
| `http://localhost:8000/api/v1/benchmarks/modelos/` | Lista os modelos (via manager). |
| `http://localhost:8000/api/v1/hardware-profiles/host-info/` | Confirma detecção do host. |

---

## 7. Troubleshooting

- **Manager não fica *healthy*** → ainda baixando o modelo inicial; acompanhe
  `docker compose logs -f ollama-images-manager`. O backend só sobe quando ele fica healthy.
- **`/executar/` retorna 503** → Docker inacessível ao backend (socket montado?).
- **Célula com "modelo não encontrado" (404)** → o modelo não está no volume compartilhado;
  o backend tenta baixar via manager no início da execução — veja os logs do backend.
- **CORS bloqueado** → adicione a origem em `DJANGO_CORS_ALLOWED_ORIGINS`.
- **Células com TIMEOUT** → inferência CPU-only é lenta; aumente `timeout_seconds` do
  benchmark (default 300s) ou use um modelo/perfil menos restrito.
- **`docker compose down -v`** → remove o volume `ollama_models`; o modelo é rebaixado no
  próximo `up`.
