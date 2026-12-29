# Smart Greenhouse DT: task runner (contract 7.3). Works on Windows (Git Bash + GNU make) and Linux/macOS.
SHELL := bash
.DEFAULT_GOAL := help

ifeq ($(OS),Windows_NT)
  VENV_BIN := .venv/Scripts
  PY_BOOT  := py -3.12
else
  VENV_BIN := .venv/bin
  PY_BOOT  := python3
endif
PY   := $(VENV_BIN)/python
PIP  := $(PY) -m pip
COMPOSE := docker compose

.PHONY: help setup lint test test-int up down app-up sim sim-fast sim-external twin recorder \
        calibrate experiments flows fw-build fw-pack bridge-on bridge-off figures demo smoke latency release-check

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*## ' Makefile | sed 's/:.*## /\t/'

setup: ## Create venv and install ghdt with dev extras
	@test -x "$(PY)" || test -x "$(PY).exe" || $(PY_BOOT) -m venv .venv
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -e ".[dev]"
	@test -f .env || cp .env.example .env

lint: ## ruff check
	$(PY) -m ruff check src tests demo

test: ## Unit + contract tests (offline, < 60 s)
	$(PY) -m pytest tests/unit tests/contract -q

test-int: ## Integration tests (needs `make up`)
	GHDT_INT=1 $(PY) -m pytest tests/integration -q

up: ## Start core containers and wait until healthy
	@test -f .env || cp .env.example .env
	$(COMPOSE) up -d --build --wait --wait-timeout 180 mosquitto influxdb grafana nodered

down: ## Stop containers (data volumes are kept)
	$(COMPOSE) --profile app down

app-up: ## Start python services in containers (profile app)
	$(COMPOSE) --profile app up -d --build

sim: ## Run plant + python edge at SIM_SPEED
	$(VENV_BIN)/ghdt-sim

sim-fast: ## Run sim at 10x
	$(VENV_BIN)/ghdt-sim --speed 10

sim-external: ## Plant only; edge is the Wokwi firmware (mode B)
	$(VENV_BIN)/ghdt-sim --edge external

twin: ## Run the twin service
	$(VENV_BIN)/ghdt-twin

recorder: ## Run the recorder
	$(VENV_BIN)/ghdt-recorder

calibrate: ## Calibrate twin parameters
	$(VENV_BIN)/ghdt-calibrate all

experiments: ## Run experiments and figures
	$(VENV_BIN)/ghdt-experiments all

flows: ## Regenerate Node-RED flows
	@if [ -f nodered/build_flows.py ]; then $(PY) nodered/build_flows.py; else echo "TODO: T09"; fi

fw-build: ## Compile firmware with PlatformIO
	@if [ -f firmware/platformio.ini ]; then cd firmware && "../$(VENV_BIN)/pio" run; else echo "TODO: T04"; fi

fw-pack: ## Pack firmware for wokwi.com
	@if [ -f firmware/tools/pack_wokwi.py ]; then $(PY) firmware/tools/pack_wokwi.py; else echo "TODO: T04"; fi

bridge-on: ## Bridge team topics to HiveMQ (mode B)
	$(PY) -c "from ghdt.common.settings import Settings; from pathlib import Path; t = Path('mosquitto/bridge.conf.template').read_text(); Path('mosquitto/conf.d/bridge.conf').write_bytes(t.replace('\$${TEAM_ID}', Settings.load().team_id).encode())"
	$(COMPOSE) restart mosquitto

bridge-off: ## Remove the bridge
	$(PY) -c "from pathlib import Path; Path('mosquitto/conf.d/bridge.conf').unlink(missing_ok=True)"
	$(COMPOSE) restart mosquitto

figures: ## Regenerate report schematic, hardware tables and diagrams (experiment figures: make experiments)
	$(PY) report/schematic/schematic.py
	bash report/diagrams/render.sh

demo: ## up + sim/twin/recorder on this host, print URLs, follow the twin log (SPEED=10 MODE=twin)
	bash scripts/demo.sh

smoke: ## 60-s smoke check (needs `make up`)
	bash scripts/smoke.sh

latency: ## Loop latency table (needs `make up`) -> report/tables/latency.md
	$(PY) -m ghdt.experiments.latency --n 100

release-check: ## Final release check: lint, tests, services, integration, calibration, short experiment, firmware
	$(MAKE) lint test
	$(MAKE) up
	$(MAKE) test-int
	$(VENV_BIN)/ghdt-calibrate evaluate
	$(VENV_BIN)/ghdt-experiments control --hours 2 --out data/runs/release-check
	$(PY) firmware/tools/check_diagram.py
	cd firmware && "../$(VENV_BIN)/pio" run
	@echo "RELEASE CHECK OK"
