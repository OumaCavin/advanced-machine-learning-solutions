# SDS 6217 Question Atlas - developer entry points

PYTHON ?= python3
PIP    ?= $(PYTHON) -m pip

.DEFAULT_GOAL := help

.PHONY: help install build diagrams test lint typecheck check drift diagrams-drift serve screenshots all clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Install the project and its development dependencies
	$(PIP) install -e ".[dev]"

build: ## Regenerate the sanitised source document, the payload and the report
	$(PYTHON) -m pipeline build

diagrams: ## Render the Mermaid sources to SVG
	$(PYTHON) -m pipeline diagrams

test: ## Run the test suite
	$(PYTHON) -m pytest -v

lint: ## Lint the Python sources
	ruff check pipeline tools tests

typecheck: ## Type check the pipeline
	mypy pipeline --ignore-missing-imports

check: ## Run the repository compliance checks
	$(PYTHON) tools/check_repo.py

drift: ## Verify the committed artefacts match a fresh pipeline run
	$(PYTHON) tools/check_drift.py

diagrams-drift: ## Verify the rendered diagrams still match their Mermaid sources
	$(PYTHON) tools/check_diagram_drift.py

serve: ## Serve the application locally on port 8000
	@echo "Serving http://127.0.0.1:8000"
	@cd app && $(PYTHON) -m http.server 8000

screenshots: ## Capture the application screenshots
	$(PYTHON) tools/e2e_check.py

all: lint test check build diagrams ## Run every gate in order

clean: ## Remove caches and build artefacts
	rm -rf .pytest_cache .ruff_cache .mypy_cache .coverage htmlcov
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +