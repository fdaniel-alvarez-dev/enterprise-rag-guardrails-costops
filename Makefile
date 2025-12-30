.PHONY: setup lint typecheck test unit integration e2e run-local down-local ingest seed-budgets seed-policies drift deploy-aws destroy-aws

PY := $(shell command -v python3.11 >/dev/null 2>&1 && echo python3.11 || echo python3)
VENV := .venv

setup:
	$(PY) -m venv $(VENV)
	$(VENV)/bin/pip install -U pip
	$(VENV)/bin/pip install -r requirements.txt -r requirements-dev.txt

lint:
	$(VENV)/bin/ruff check .

typecheck:
	$(VENV)/bin/mypy app tests

unit:
	$(VENV)/bin/pytest -m "not integration and not e2e"

integration:
	$(VENV)/bin/pytest -m integration

e2e:
	$(VENV)/bin/pytest -m e2e

test: lint typecheck unit

run-local:
	test -f .env || cp .env.example .env
	docker compose up -d --build
	@echo "API: http://localhost:8000/docs"

down-local:
	docker compose down -v

ingest:
	$(VENV)/bin/python scripts/ingest.py

seed-budgets:
	$(VENV)/bin/python scripts/seed_budgets.py

seed-policies:
	$(VENV)/bin/python scripts/seed_policies.py

drift:
	$(VENV)/bin/python jobs/drift_monitor.py

deploy-aws:
	cd terraform && terraform init && terraform apply

destroy-aws:
	cd terraform && terraform destroy
