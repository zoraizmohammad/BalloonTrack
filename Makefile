PYTHON ?= .venv/bin/python
NPM ?= npm

.PHONY: setup demo test lint build firmware-build

setup:
	python3.11 -m venv .venv
	$(PYTHON) -m pip install -r requirements.lock
	$(PYTHON) -m pip install --no-deps -e .
	cd dashboard && $(NPM) ci
	cd dashboard && $(NPM) run build

demo:
	$(PYTHON) -m balloontrack.cli demo

test:
	$(PYTHON) -m pytest -q
	cd dashboard && $(NPM) test
	cd firmware && node tests/check_vectors.cjs

lint:
	$(PYTHON) -m black --check src tests tools
	$(PYTHON) -m mypy src/balloontrack
	cd dashboard && $(NPM) run lint

build:
	cd dashboard && $(NPM) run build

firmware-build:
	cd firmware && idf.py build
