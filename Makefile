.DEFAULT_GOAL := help
COMPOSE := docker compose --env-file .env -f infra/compose/compose.yaml
TOOLS := $(COMPOSE) run --rm --build tools
WEB_TOOLS := $(COMPOSE) run --rm --build web-tools
SCAN := docker run --rm -v "$(CURDIR):/repo:ro"

.PHONY: help setup up down logs check test seed e2e contracts storybook format test-secrets scan

help: ## Show these commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-13s %s\n", $$1, $$2}'

.env:
	cp .env.example .env

setup: .env ## Prepare this copy of the project (run once)
	git config core.hooksPath .githooks

up: setup ## Start Aasan
	$(COMPOSE) up --detach --build --wait
	@. ./.env; echo "Aasan:     http://localhost:$${AASAN_WEB_PORT:-3000}"; \
		echo "Aasan API: http://localhost:$${AASAN_API_PORT:-8000}/docs"

down: .env ## Stop Aasan; data is kept
	$(COMPOSE) down

logs: .env ## Follow the logs
	$(COMPOSE) logs --follow

check: .env ## Run every code check and test
	$(TOOLS) sh -c "ruff format --check . && ruff check . && mypy && lint-imports --no-cache && pytest"
	$(WEB_TOOLS) npm run check

test: .env ## Run the tests only
	$(TOOLS) pytest

seed: .env ## Add sample events and accounts, and show the accounts
	$(COMPOSE) run --rm seed

e2e: seed ## Go through the running site in a real browser
	$(COMPOSE) run --rm --build e2e

contracts: .env ## Rewrite the API description and its TypeScript client
	$(TOOLS) python -m scripts.describe_api
	$(WEB_TOOLS) npm run generate --workspace @aasan/contracts

storybook: .env ## Show every component at http://localhost:6006
	$(COMPOSE) run --rm --build --service-ports web-tools npm run storybook --workspace @aasan/web

format: .env ## Fix formatting and simple problems
	$(TOOLS) sh -c "ruff format . && ruff check --fix ."
	$(WEB_TOOLS) npm run format --workspace @aasan/web

test-secrets: ## Prove that the commit hook blocks keys
	sh tests/secrets/test-hook.sh

scan: ## Look for secrets, risky code and vulnerable packages
	$(SCAN) ghcr.io/gitleaks/gitleaks:v8.30.1 dir /repo --no-banner --redact
	$(SCAN) -w /repo semgrep/semgrep:1.190.0 semgrep scan --error --metrics=off --config p/default --config p/python --config p/typescript --config p/dockerfile .
	$(SCAN) ghcr.io/aquasecurity/trivy:0.77.0 filesystem /repo --quiet --scanners vuln,misconfig --severity HIGH,CRITICAL --exit-code 1
	docker build --quiet --target runtime --tag aasan-api:scan apps/api
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock ghcr.io/aquasecurity/trivy:0.77.0 image --quiet --scanners vuln --ignore-unfixed --severity HIGH,CRITICAL --exit-code 1 aasan-api:scan
	docker build --quiet --target runtime --tag aasan-web:scan --file apps/web/Dockerfile .
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock ghcr.io/aquasecurity/trivy:0.77.0 image --quiet --scanners vuln --ignore-unfixed --severity HIGH,CRITICAL --exit-code 1 aasan-web:scan
