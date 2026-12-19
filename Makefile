PYTHON ?= python3

.PHONY: generate lint typecheck test check sync-spec

# Regenerates src/tesseractpro/_generated from spec/.
generate:
	$(PYTHON) scripts/generate.py

lint:
	$(PYTHON) -m ruff check src tests examples scripts
	$(PYTHON) -m ruff format --check src tests examples scripts

typecheck:
	$(PYTHON) -m mypy

test:
	$(PYTHON) -m pytest

check: lint typecheck test

# make sync-spec MONOREPO=../tesseractpro
sync-spec:
	PYTHON=$(PYTHON) scripts/sync-spec.sh "$(MONOREPO)"
