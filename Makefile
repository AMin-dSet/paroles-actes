# Run from the repository root. Requires GNU make (Windows: `winget install ezwinports.make`).

ifeq ($(OS),Windows_NT)
  BIN := .venv/Scripts
else
  BIN := .venv/bin
endif
PY  := $(BIN)/python
DBT := $(BIN)/dbt --no-version-check
DBT_ARGS := --project-dir dbt --profiles-dir dbt

.PHONY: all install ingest build lint format test analysis clean help

all: ingest build test ## Full pipeline from scratch

install: ## Install project and dev tools in .venv, enable pre-commit
	python -m venv .venv
	$(PY) -m pip install -e ".[dev]"
	$(BIN)/pre-commit install

ingest: ## Download AN open data into data/raw and data/warehouse.duckdb
	$(PY) ingestion/votes/an_scrutins.py

build: ## dbt seeds, models and tests
	$(DBT) build $(DBT_ARGS)

analysis: ## Prototype: group cohesion and agreement (CSV in data/out)
	$(PY) analysis/accord_groupes.py

lint: ## ruff lint + format check
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

format: ## Apply ruff fixes and formatting
	$(BIN)/ruff check --fix .
	$(BIN)/ruff format .

test: ## Python unit tests
	$(PY) -m pytest

clean: ## Remove dbt artefacts and the warehouse (raw downloads are kept)
	rm -rf dbt/target dbt/logs logs data/warehouse.duckdb data/out

help: ## List targets
	@grep -E "^[a-z]+:.*##" Makefile | sed "s/:.*## / : /"
