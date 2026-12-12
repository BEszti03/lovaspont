SHELL := /bin/bash
PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
COMPOSE ?= docker compose
TEST_DATABASE_URL ?= postgresql+psycopg://lovaspont:lovaspont_dev_only@localhost:5432/lovaspont_test

.PHONY: help venv lint format test test-unit test-integration test-e2e up down logs backup restore security ci image deploy bootstrap

help:
	@echo "make venv             – virtuális környezet + függőségek"
	@echo "make lint             – ruff check + format check"
	@echo "make test             – unit + integrációs tesztek (valódi PostgreSQL)"
	@echo "make test-e2e         – a futó compose stack ellen"
	@echo "make up / down        – teljes helyi stack"
	@echo "make backup/restore   – mentés és visszaállítás-próba"
	@echo "make security         – gitleaks, trivy, syft"
	@echo "make ci               – a CI lokális megfelelője"

venv:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip
	$(BIN)/pip install -r requirements-dev.txt

lint:
	$(BIN)/ruff check app tests alembic
	$(BIN)/ruff format --check app tests alembic

format:
	$(BIN)/ruff format app tests alembic
	$(BIN)/ruff check --fix app tests alembic

test-unit:
	$(BIN)/pytest tests/unit -q

test-integration:
	$(COMPOSE) up -d db
	@until $(COMPOSE) exec -T db pg_isready -U $${POSTGRES_USER:-lovaspont} >/dev/null 2>&1; do sleep 1; done
	DATABASE_URL=$(TEST_DATABASE_URL) $(BIN)/pytest tests/integration -q

test: test-unit test-integration

test-e2e:
	scripts/wait-for-health.sh
	$(BIN)/pytest tests/e2e -m e2e -q

up:
	$(COMPOSE) up -d --build
	scripts/wait-for-health.sh
	@echo "API:        http://localhost:$${API_PORT:-8000}"
	@echo "OpenAPI:    http://localhost:$${API_PORT:-8000}/docs"
	@echo "Prometheus: http://localhost:$${PROMETHEUS_PORT:-9090}"
	@echo "Grafana:    http://localhost:$${GRAFANA_PORT:-3000}"

down:
	$(COMPOSE) --profile ops down

logs:
	$(COMPOSE) logs -f api

backup:
	scripts/backup.sh

restore:
	@test -n "$(DUMP)" || (echo "Használat: make restore DUMP=backups/....dump"; exit 1)
	scripts/restore.sh "$(DUMP)"

security:
	scripts/security-scan.sh

image:
	scripts/build-image.sh

ci: lint test
	$(COMPOSE) up -d --build
	scripts/wait-for-health.sh
	$(BIN)/pytest tests/e2e -m e2e -q
	scripts/security-scan.sh

deploy:
	scripts/deploy.sh staging
	scripts/deploy.sh production

bootstrap:
	REPO_URL=$${REPO_URL:?Add meg a REPO_URL-t} scripts/bootstrap-all.sh
