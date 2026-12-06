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
        calibrate experiments flows fw-build fw-pack bridge-on bridge-off figures demo release-check

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*## ' Makefile | sed 's/:.*## /\t/'

setup: ## Create venv and install ghdt with dev extras
	@test -x "$(PY)" || test -x "$(PY).exe" || $(PY_BOOT) -m venv .venv
	$(PIP) install -q --upgrade pip
	$(PIP) install -q -e ".[dev]"
	@test -f .env || cp .env.example .env

lint: ## ruff check
	$(PY) -m ruff check src tests

test: ## Unit + contract tests (offline, < 60 s)
	$(PY) -m pytest tests/unit tests/contract -q

test-int: ## Integration tests (needs `make up`)
	GHDT_INT=1 $(PY) -m pytest tests/integration -q

up: ## Start core containers
	$(COMPOSE) up -d

down: ## Stop containers
	$(COMPOSE) down

app-up: ## Start python services in containers (profile app)
	$(COMPOSE) --profile app up -d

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
	@echo "TODO: T05/T12"

bridge-off: ## Remove the bridge
	@echo "TODO: T05/T12"

figures: ## Regenerate report figures
	@echo "TODO: T11/T13"

demo: ## up + app-up + print URLs
	@echo "TODO: T10"

release-check: ## Final release check
	@echo "TODO: T15"
