.PHONY: help start stop restart build rebuild logs bash test health

PROJECT_NAME ?= sudoku
DC := docker compose -p $(PROJECT_NAME)

help:
	@echo "Docker:"
	@echo "  make start               - Start containers"
	@echo "  make stop                - Stop containers"
	@echo "  make restart             - Restart containers"
	@echo "  make build               - Build and start containers"
	@echo "  make rebuild             - Rebuild images from scratch"
	@echo "  make logs                - Tail container logs"
	@echo "  make bash                - Shell into the backend container"
	@echo "  make health              - Health check at localhost:8080 (requires running stack)"
	@echo ""
	@echo "Testing:"
	@echo "  make test                - Run JS and Python test suites"

# ── Docker ─────────────────────────────────────────────────────────────────────

start:
	$(DC) up -d --remove-orphans

stop:
	$(DC) down

restart:
	$(DC) restart

build:
	$(DC) up -d --force-recreate --build --remove-orphans

rebuild:
	$(DC) down
	$(DC) build --no-cache
	$(DC) up -d

logs:
	$(DC) logs -f

bash:
	$(DC) exec backend sh

health:
	curl -sf http://localhost:8080/api/health | python3 -m json.tool

# ── Testing ────────────────────────────────────────────────────────────────────

test:
	npm test -- --run
	pytest api/
