.DEFAULT_GOAL := help

# Diretórios
FRONTEND_DIR := Frontend
BACKEND_DIR  := Backend

# Setup
ENV_FILE     := .env
ENV_EXAMPLE  := .env.example

.PHONY: help
help: ## Lista os comandos disponíveis
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Setup / Bootstrap
# ---------------------------------------------------------------------------
.PHONY: setup
setup: env check-docker ## Prepara o ambiente: cria .env e valida o Docker
	@echo ""
	@echo "✅ Pronto. Rode 'make up' para subir tudo (frontend + backend + ollama-images-manager)."
	@echo "   O modelo inicial (llama3.2:1b) é baixado automaticamente no primeiro 'up'."

.PHONY: env
env: ## Cria o .env a partir do .env.example (se ainda não existir)
	@if [ -f "$(ENV_FILE)" ]; then \
		echo "✓ $(ENV_FILE) já existe — mantido."; \
	else \
		cp "$(ENV_EXAMPLE)" "$(ENV_FILE)"; \
		echo "✓ $(ENV_FILE) criado a partir de $(ENV_EXAMPLE). Revise os valores antes de subir."; \
	fi

.PHONY: check-docker
check-docker: ## Verifica se o Docker está instalado e rodando (necessário p/ /executar/)
	@command -v docker >/dev/null 2>&1 || { \
		echo "✗ Docker não encontrado. Instale o Docker Desktop: https://www.docker.com/products/docker-desktop/"; \
		exit 1; }
	@docker info >/dev/null 2>&1 || { \
		echo "✗ Docker instalado, mas não está rodando. Abra o Docker Desktop e tente novamente."; \
		exit 1; }
	@echo "✓ Docker instalado e em execução."

# ---------------------------------------------------------------------------
# Frontend (Next.js)
# ---------------------------------------------------------------------------
.PHONY: front
front: ## Roda apenas o frontend em modo dev
	cd $(FRONTEND_DIR) && npm run dev

# Host da API consumido pelo front-dev (Node, sem Docker). Sobrescreva se o
# túnel ngrok mudar: make front-dev FRONT_DEV_API=https://novo-host/api/v1
FRONT_DEV_API ?= https://pointless-upriver-definite.ngrok-free.dev/api/v1

.PHONY: front-dev
front-dev: ## Roda o frontend via Node (sem Docker) apontando pra API ngrok
	cd $(FRONTEND_DIR) && NEXT_PUBLIC_API_URL=$(FRONT_DEV_API) npm run dev

.PHONY: front-install
front-install: ## Instala as dependências do frontend
	cd $(FRONTEND_DIR) && npm install

.PHONY: front-build
front-build: ## Gera o build de produção do frontend
	cd $(FRONTEND_DIR) && npm run build

.PHONY: front-lint
front-lint: ## Roda o lint do frontend
	cd $(FRONTEND_DIR) && npm run lint

# ---------------------------------------------------------------------------
# Backend (Django)
# ---------------------------------------------------------------------------
.PHONY: back
back: ## Roda apenas o backend (Django runserver)
	cd $(BACKEND_DIR) && python manage.py runserver

.PHONY: back-install
back-install: ## Instala as dependências do backend
	cd $(BACKEND_DIR) && pip install -r requirements.txt

.PHONY: back-migrate
back-migrate: ## Aplica as migrações do banco de dados
	cd $(BACKEND_DIR) && python manage.py migrate

.PHONY: back-test
back-test: ## Roda os testes do backend
	cd $(BACKEND_DIR) && pytest

# ---------------------------------------------------------------------------
# Docker
# ---------------------------------------------------------------------------
.PHONY: up
up: ## Sobe os serviços via docker-compose
	docker compose up -d --build

.PHONY: down
down: ## Derruba os serviços do docker-compose
	docker compose down

.PHONY: logs
logs: ## Acompanha os logs dos containers
	docker compose logs -f

# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------
.PHONY: install
install: front-install back-install ## Instala dependências de front e back
