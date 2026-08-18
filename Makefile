.DEFAULT_GOAL := help

# Diretórios
FRONTEND_DIR := Frontend
BACKEND_DIR  := Backend

.PHONY: help
help: ## Lista os comandos disponíveis
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ---------------------------------------------------------------------------
# Frontend (Next.js)
# ---------------------------------------------------------------------------
.PHONY: front
front: ## Roda apenas o frontend em modo dev
	cd $(FRONTEND_DIR) && npm run dev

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
