# Run from the repository root. Requires GNU make (Windows: `winget install ezwinports.make`).
# Recipes must work both in cmd.exe (make on Windows without sh) and in sh.

ifeq ($(OS),Windows_NT)
  PY        := .venv\Scripts\python
  RUFF      := .venv\Scripts\ruff
  PRECOMMIT := .venv\Scripts\pre-commit
  DBT_FROM_DBT_DIR := ..\.venv\Scripts\dbt
else
  PY        := .venv/bin/python
  RUFF      := .venv/bin/ruff
  PRECOMMIT := .venv/bin/pre-commit
  DBT_FROM_DBT_DIR := ../.venv/bin/dbt
endif
# dbt runs from dbt/ (profiles.yml and the DuckDB path are relative to it)
DBT := cd dbt && $(DBT_FROM_DBT_DIR) --no-version-check

.PHONY: all install ingest debats discours presse flux youtube chaines lois images maj build lint format test figures site explore graphe clean help

all: ingest build test figures ## Full pipeline from scratch

install: ## Install project and dev tools in .venv, enable pre-commit
	python -m venv .venv
	$(PY) -m pip install -e ".[dev]"
	$(PRECOMMIT) install

ingest: ## Download AN open data (16th and 17th legislatures) into data/warehouse.duckdb
	$(PY) ingestion/votes/an_scrutins.py

debats: ## Download AN sitting reports (full text of the debates) into data/warehouse.duckdb
	$(PY) ingestion/debats/an_comptes_rendus.py

discours: ## Download the metadata of vie-publique.fr public speeches (DILA)
	$(PY) ingestion/discours/dila_discours.py

presse: ## Collect media RSS feeds (run at least daily: feeds only keep their last items)
	$(PY) ingestion/presse/rss.py

flux: ## Check candidate media sites: legal signals and RSS feeds (report in data/out)
	$(PY) ingestion/presse/decouvrir_flux.py

youtube: ## Collect public metadata of the YouTube channels of dbt/seeds/chaines_youtube.csv
	$(PY) ingestion/influence/youtube.py

chaines: ## Candidate YouTube channels from Wikidata, checked with the API (data/out)
	$(PY) ingestion/influence/decouvrir_chaines.py

bluesky: ## Collect the public posts of the Bluesky accounts of dbt/seeds/comptes_bluesky.csv
	$(PY) ingestion/reseaux/bluesky.py

comptes-bluesky: ## Candidate Bluesky accounts from Wikidata, checked with the public API (data/out)
	$(PY) ingestion/reseaux/decouvrir_comptes_bluesky.py

lois: ## Legislative files of the Assemblée, laws of Légifrance and of the Journal officiel, summaries
	$(PY) ingestion/lois/an_dossiers.py --force
	$(PY) ingestion/lois/lois_publiees.py
	$(PY) ingestion/lois/resumes_vie_publique.py --archives

images: ## Free portraits and logos of Wikimedia Commons, with their credits
	$(PY) ingestion/images/wikimedia.py

maj: ## Update every source that has something new, then dbt and the website (same as the scheduled task)
	$(PY) ingestion/mise_a_jour.py

build: ## dbt seeds, models and tests
	$(DBT) build
	-$(PY) scripts/graphify_dbt.py

figures: ## Figures (HTML in data/out): group agreement, chronology, YouTube guests, positions
	$(PY) analysis/graph_accord_groupes.py
	$(PY) analysis/graph_chronologie.py
	$(PY) analysis/graph_invites.py
	$(PY) analysis/graph_positions.py

site: ## Local website: themes (outlets, groups, people), laws, deputies and parties (data/out/site/index.html)
	$(PY) analysis/construire_site.py --ouvrir

explore: ## Browse a snapshot of the warehouse in the DuckDB web UI (collectors and dbt can run meanwhile)
	$(PY) analysis/explore_warehouse.py

graphe: ## Refresh the graphify code graph, dbt lineage included (no LLM)
	$(DBT) parse
	$(PY) scripts/graphify_dbt.py

lint: ## ruff lint + format check
	$(RUFF) check .
	$(RUFF) format --check .

format: ## Apply ruff fixes and formatting
	$(RUFF) check --fix .
	$(RUFF) format .

test: ## Python unit tests
	$(PY) -m pytest

clean: ## Remove dbt artefacts and the warehouse (raw downloads are kept)
	$(PY) -c "import pathlib, shutil; [shutil.rmtree(p, ignore_errors=True) for p in (\"dbt/target\", \"dbt/logs\", \"logs\", \"data/out\")]; pathlib.Path(\"data/warehouse.duckdb\").unlink(missing_ok=True)"

help: ## List targets
	@$(PY) -c "import re; [print(f\"{m[0]:10} {m[1]}\") for m in re.findall(r\"^([a-z]+):.*## (.*)$$\", open(\"Makefile\").read(), re.M)]"
