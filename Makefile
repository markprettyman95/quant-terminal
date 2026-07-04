# qtt — quant terminal. All Python targets use the project venv explicitly.
PY      := .venv/bin/python
PORT    ?= 8756
APP     := dist/QuantTerminal.app

.PHONY: install backend test lint typecheck check app open-app clean

install:            ## install the package + dev tools into .venv
	$(PY) -m pip install -e ".[dev]"

backend:            ## run the local API server (Ctrl-C to stop)
	$(PY) -m qtt.server --port $(PORT)

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests scripts

typecheck:
	$(PY) -m mypy src

check: lint typecheck test   ## full quality gate

app:                ## compile the SwiftUI app and assemble dist/QuantTerminal.app
	bash scripts/build_app.sh

open-app: app       ## build then launch the app (expects `make backend` running)
	open $(APP)

clean:
	rm -rf macapp/.build dist .pytest_cache .mypy_cache .ruff_cache
