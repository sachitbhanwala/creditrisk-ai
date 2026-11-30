PYTHON ?= .venv/bin/python
PIP = $(PYTHON) -m pip
PIPELINE = $(PYTHON) -m ml.pipelines.cli
export OMP_NUM_THREADS ?= 2
export OPENBLAS_NUM_THREADS ?= 2

.PHONY: install download prepare train evaluate promote migrate load-database api frontend tracking test lint build compose
install:
	python3.11 -m venv .venv
	$(PIP) install -r backend/requirements-dev.txt
	npm --prefix frontend ci

download:
	$(PIPELINE) download

prepare:
	$(PIPELINE) prepare

train:
	$(PIPELINE) train

evaluate:
	$(PIPELINE) evaluate "$(VERSION)"

promote:
	$(PIPELINE) promote "$(VERSION)"

migrate:
	$(PYTHON) -m alembic upgrade head

load-database:
	$(PIPELINE) load-database

api:
	$(PYTHON) -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

frontend:
	npm --prefix frontend run dev

tracking:
	.venv/bin/mlflow server --host 127.0.0.1 --port 5000 --workers 1 --backend-store-uri sqlite:///$(CURDIR)/artifacts/mlflow.db --artifacts-destination "$(CURDIR)/artifacts/mlflow-http"

test:
	$(PYTHON) -m pytest

lint:
	.venv/bin/ruff check backend ml scripts
	.venv/bin/ruff format --check backend ml scripts
	npm --prefix frontend run lint

build:
	npm --prefix frontend run build

compose:
	docker compose up --build -d
