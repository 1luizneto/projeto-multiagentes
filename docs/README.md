# Edge Computing LLM — Documentação

Framework de avaliação (benchmark) de **SLMs** (Small Language Models) executados em
**ambientes edge simulados**. O sistema mede latência, throughput, consumo de recursos
(RAM/CPU/temperatura) e qualidade de resposta de modelos servidos pelo **Ollama**,
executando cada inferência dentro de um **container Docker restrito** a um perfil de
hardware (vCPUs/RAM) — reproduzindo, num servidor comum, as limitações de um dispositivo
de borda.

## O que este projeto faz

1. O usuário cadastra **perfis de hardware** (ex.: `raspberry-pi-4` = 4 vCPUs, 2 GB RAM),
   validados contra a capacidade real da máquina host.
2. Monta uma **configuração de benchmark**: 1–3 modelos SLM, 1–5 perfis de hardware,
   prompts (texto ou multimodais), parâmetros de geração e número de repetições (N).
3. Dispara a execução. O backend monta a matriz `modelo × perfil × prompt × N` e roda
   cada célula **sequencialmente**, subindo um container Ollama limitado ao perfil da célula.
4. Para cada inferência, coleta métricas de latência (tokens/s, TTFT), consumo de recursos
   (pico de RAM, CPU% médio, clock, temperatura, throttling) e qualidade da resposta.
5. Expõe progresso, resultados agregados e as células individuais via API REST, consumidos
   por um dashboard web.

## Índice da documentação

| Documento | Conteúdo |
|-----------|----------|
| [arquitetura.md](./arquitetura.md) | **Domínios arquiteturais e suas ligações** (diagramas), fluxo de execução, decisões-chave |
| [stacks.md](./stacks.md) | Todas as tecnologias usadas (backend, frontend, infra) e por quê |
| [backend.md](./backend.md) | Estrutura do backend Django: apps, modelos, serviços, endpoints da API |
| [frontend.md](./frontend.md) | Estrutura do frontend Next.js: telas, componentes, camada de conexão |
| [setup.md](./setup.md) | Como rodar localmente e via Docker, variáveis de ambiente, como as partes se conectam |
| [sprint-03.md](./sprint-03.md) | **Sprint 03 (Multiagentes):** classificação de sentimento com B2W, métricas objetivas e relatório CSV |
| [planejamento-adaptativo.md](./planejamento-adaptativo.md) | Estratégias de planejamento adaptativo (exaustivo, halving, racing) comparadas por replay de uma rodada gravada |

## Comandos (Makefile)

Rode `make help` para listar todos os comandos disponíveis.

### Setup

| Comando | O que faz |
|---------|-----------|
| `make install` | Instala dependências do frontend **e** do backend |
| `make front-install` | Instala apenas as dependências do frontend (`npm install`) |
| `make back-install` | Instala apenas as dependências do backend (`pip install -r requirements.txt`) |

### Frontend (Next.js)

| Comando | O que faz |
|---------|-----------|
| `make front` | Roda o frontend em modo dev (`npm run dev` — http://localhost:3000) |
| `make front-build` | Gera o build de produção |
| `make front-lint` | Roda o lint |

### Backend (Django)

| Comando | O que faz |
|---------|-----------|
| `make back` | Roda o backend (`python manage.py runserver` — http://localhost:8000) |
| `make back-migrate` | Aplica as migrações do banco de dados |
| `make back-test` | Roda os testes (`pytest`) |

### Docker

| Comando | O que faz |
|---------|-----------|
| `make up` | Sobe os serviços via `docker compose up -d --build` |
| `make down` | Derruba os serviços do docker-compose |
| `make logs` | Acompanha os logs dos containers |

## Visão em uma imagem

```mermaid
flowchart LR
    User([Usuário]) --> FE["Frontend<br/>Next.js 16 / React 19"]
    FE -->|"HTTP/JSON<br/>REST /api/v1"| BE["Backend<br/>Django 6 + DRF"]
    BE -->|"SDK Docker<br/>(docker.sock)"| DK["Containers Ollama<br/>restritos por perfil"]
    DK -->|"HTTP :11434"| OLL["ollama serve<br/>(inferência)"]
    BE --> DB[("SQLite<br/>db.sqlite3")]
```

## Estrutura de pastas (raiz)

```
edge-computing-llm/
├── Backend/            # API Django + orquestração de benchmarks
├── Frontend/           # Dashboard Next.js
├── specs/              # Especificações por User Story (spec-driven development)
├── docker-compose.yml  # Sobe o backend com acesso ao Docker do host
├── .env.example        # Modelo de variáveis de ambiente
└── docs/               # (esta documentação)
```

> **Nota sobre `specs/`**: o projeto segue *spec-driven development*. Cada pasta
> (`001-criar-perfil-hardware`, `010-iniciar-execucao-benchmark`, etc.) contém a
> especificação funcional (`spec.md`), plano (`plan.md`), modelo de dados
> (`data-model.md`), pesquisa de decisões (`research.md`) e tarefas (`tasks.md`) de uma
> User Story. São a fonte de verdade dos requisitos (referenciados no código como
> `US-01`, `US-10`, `FR-002`, etc.).
