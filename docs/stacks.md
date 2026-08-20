# Stacks & Tecnologias

Panorama completo das tecnologias usadas no projeto, agrupadas por camada, com a versão e o
papel de cada uma.

---

## Backend — API & Orquestração

| Tecnologia | Versão | Papel |
|-----------|--------|-------|
| **Python** | 3.12 | Linguagem do backend (imagem `python:3.12-slim`). |
| **Django** | 6.0.6 | Framework web / ORM / admin. Estrutura em apps por domínio. |
| **Django REST Framework** | 3.16.0 | Camada de API REST (ViewSets, Serializers, Routers). |
| **drf-spectacular** | 0.30.0 | Geração automática de schema **OpenAPI 3** + UIs Swagger e Redoc. |
| **django-cors-headers** | 4.9.0 | CORS para o frontend consumir a API de outra origem. |
| **ollama** (SDK Python) | 0.6.2 | Cliente da API do Ollama (`generate`, `chat`, `list`, `pull`, `show`). |
| **docker** (SDK Python) | 7.1.0 | Cria/gerencia os containers Ollama restritos por perfil (limites de CPU/RAM via cgroup). |
| **httpx** | 0.28.1 | Cliente HTTP subjacente; detecção de timeout de inferência. |
| **psutil** | 7.0.0 | Detecção do hardware real do host e amostragem de CPU/RAM/clock/temperatura durante a inferência. |
| **Pillow** | 12.2.0 | Validação/decodificação de imagens dos prompts multimodais (formato, dimensões, tamanho). |
| **PyYAML** | 6.0.3 | Export/import de snapshots de configuração em YAML. |
| **gunicorn** | 23.0.0 | Servidor WSGI de produção (3 workers no `entrypoint.sh`). |
| **python-json-logger** | 3.3.0 | Logging estruturado em JSON. |
| **pytest / pytest-django** | 8.4.0 / 4.11.1 | Testes (unitários, de API e de integração com Docker real). |
| **SQLite** | — | Banco de dados (arquivo `db.sqlite3` em volume persistente). |

### Estrutura Django (apps por domínio)

- `config` — settings, URLs raiz, WSGI/ASGI.
- `benchmarks` — domínio central (configuração, execução, analytics).
- `hardware_profiles` — perfis de hardware + detecção do host.
- `execucao_benchmark` — orquestração de containers Docker.
- `ollama_metrics` — coleta de métricas de latência e recursos.

---

## Frontend — Dashboard

| Tecnologia | Versão | Papel |
|-----------|--------|-------|
| **Next.js** | 16.2.10 | Framework React (App Router, `src/app`). React Compiler habilitado. |
| **React** | 19.2.4 | Biblioteca de UI. |
| **TypeScript** | ^5 | Tipagem estática. |
| **Tailwind CSS** | ^4 | Estilização utilitária (via `@tailwindcss/postcss`). |
| **shadcn/ui** + **Radix UI** | 4.12.0 / 1.6.1 | Sistema de componentes acessíveis (`components/ui/*`). |
| **lucide-react** | 1.23.0 | Ícones. |
| **framer-motion** | 12.43.0 | Animações (sidebar, transições). |
| **next-themes** | 0.4.6 | Alternância de tema claro/escuro. |
| **sonner** | 2.0.7 | Notificações (toasts). |
| **class-variance-authority / clsx / tailwind-merge** | — | Composição de classes utilitárias. |
| **ESLint** | ^9 | Linting (`eslint-config-next`). |

---

## Infraestrutura & Ferramentas

| Tecnologia | Papel |
|-----------|-------|
| **Docker / Docker Compose** | Empacota o backend e dá a ele acesso ao Docker do host (Docker-outside-of-Docker) para criar containers Ollama restritos. |
| **Ollama** (`ollama/ollama`) | Runtime de inferência dos SLMs; roda dentro de cada container restrito por perfil. |
| **ngrok** | Túnel HTTPS para expor o backend ao frontend em ambiente de desenvolvimento/demo. |
| **Oracle Cloud (VPS)** | Host de deploy referenciado no `.env.example` (`DJANGO_ALLOWED_HOSTS`). |
| **Git / GitHub** | Versionamento; histórico organizado por User Story / PRs. |

---

## Resumo por camada

```mermaid
flowchart TB
    subgraph fe["Frontend"]
        A["Next.js 16 · React 19 · TypeScript<br/>Tailwind 4 · shadcn/Radix · framer-motion"]
    end
    subgraph be["Backend"]
        B["Python 3.12 · Django 6 · DRF<br/>drf-spectacular · ollama · docker · psutil · httpx"]
    end
    subgraph inf["Infra / Runtime"]
        C["Docker · Ollama · SQLite · gunicorn · ngrok"]
    end
    A -->|REST /api/v1| B --> C
```

---

## Integrações externas

- **Ollama API** (`http://<container>:11434`) — inferência de texto (`/api/generate`) e
  multimodal (`/api/chat`), listagem (`/api/tags`) e metadados de modelos (`/api/show`).
- **Docker Engine API** (via `/var/run/docker.sock`) — criação, inspeção e remoção de
  containers com limites de cgroup, leitura de estado de OOM e porta publicada.
- **Sistema operacional do host** (via `psutil`) — contagem de vCPUs, memória total,
  frequência de CPU e sensores de temperatura.
