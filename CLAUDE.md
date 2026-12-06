# Smart Greenhouse Digital Twin (ghdt)

Course IoT project (Catalogue Project 1), built in 2 days, **fully simulated, nothing purchased**.
A hidden Python "truth plant" stands in for the physical greenhouse; an ESP32 edge (Python copy or
Wokwi firmware) publishes telemetry over MQTT; a Python digital twin (first-order model + Kalman
filter + 30-min forecast + predictive controller) consumes it; InfluxDB/Grafana and Node-RED
Dashboard 2 show it. All code is written by Claude Code, **one task per session**.

## Source of truth
- `docs/TASKS.md` is the spec. Part C has tasks T00 to T15; Part D (sections 3 to 7, 11, 12) has
  every contract, equation, pin and threshold. Section numbers like "5.5" point to Part D.
- `docs/PLAN.md` is the longer build plan (same contracts, plus rationale and an Arabic summary).
  Read it only when TASKS.md is unclear; it is large.
- `contracts/**` and `src/ghdt/common/**` (created by T00) are **read-only** for every later task.
- `docs/NOTES.md` is the shared log: decisions, verify results, `CONTRACT-CHANGE REQUEST`s.

## Keep context small
- Do **not** read TASKS.md or PLAN.md whole. Read Part A (lines 17 to 31), your task section, and
  only the Part D sections it cites. Find them with `grep -n "^### " docs/TASKS.md`.
- Don't read other tasks' source files unless your task consumes their interface; read the
  interface (`src/ghdt/common/interfaces.py`, the schema, the contract md) instead.
- Use the `greenhouse-task` skill (`.claude/skills/greenhouse-task/SKILL.md`) for any "implement
  task TXX" request.

## Rules for every task (section 8 of TASKS.md, adapted to this machine)
1. Don't ask clarifying questions. Where the spec is silent, choose the simplest option that keeps
   all contracts and log the choice in `docs/NOTES.md` under the task ID.
2. **Only create or edit the files your task owns** (the task's "Owns" list). If a contract must
   change, don't change it: write `CONTRACT-CHANGE REQUEST` in `docs/NOTES.md` and work around it.
3. Python 3.12+, type hints, docstrings on public functions, `ruff check` clean. Every module starts
   with a short header comment saying *what it does and why* in plain English (the team must defend
   this code in an oral exam).
4. Unit tests: no network, fixed seeds, whole suite under 60 s.
5. Never import `ghdt.plant` or read `truth_params.yaml` from `ghdt.twin`, `ghdt.calib`
   (except dataset generation in `calib/experiments.py`, which must not pass truth params to the
   fitter) or the twin-evaluating KPI code in `ghdt.experiments`. The twin never subscribes to `sim/truth`.
6. `paho-mqtt` 2.x with `mqtt.CallbackAPIVersion.VERSION2`. Use message `ts` for all model time.
7. Done = the task's **Verify** command passes. Paste its output summary + open issues into
   `docs/NOTES.md`, then commit.

## Git workflow
- Sequential work (default): stay on `main`, one commit per task:
  `TXX: <short summary>` (e.g. `T01: truth plant physics, weather and sensors`).
- Parallel agents only: `git worktree add ../gh-TXX -b task/TXX-short-name`, merge into `main` after verify.
- Never push unless the user asks. Never commit `.env`, `.venv/`, `data/runs/`, or secrets.

## This machine: Windows 11, native (not WSL)
TASKS.md says "run inside WSL2"; this project instead runs **natively on Windows** with Git Bash
as the shell. Consequences every task must respect:
- Python: `py -3.12` (3.11 is also installed; never use it). Venv at `.venv/`, binaries in
  `.venv/Scripts/` (not `bin/`). Activate in Git Bash: `source .venv/Scripts/activate`.
- `make` is GNU make 4.4 (ezwinports). The Makefile must set `SHELL := bash` and pick the venv dir
  portably, e.g. `VENV_BIN := $(if $(filter Windows_NT,$(OS)),.venv/Scripts,.venv/bin)`.
- No host `mosquitto_sub`/`mosquitto_pub`: use
  `docker compose exec mosquitto mosquitto_sub -t 'course/+/greenhouse/#' -C 5 -v`
  (or a short paho script). Adapt verify commands that call them and note it in NOTES.md.
- Git Bash rewrites absolute paths like `/mosquitto-no-auth.conf` in `docker run/exec` args: prefix with
  `MSYS_NO_PATHCONV=1`.
- Paths with spaces: the repo lives in `.../Smart Green House`. Always quote paths in shell and Makefile.
- Line endings: keep `.sh`, `Makefile`, `*.conf` as LF (see `.gitattributes`).
- Docker Desktop (WSL2 backend) must be running for `make up`; check with `docker info`.
- PlatformIO 6.2.0 is in the venv (`pio`); first `pio run` downloads the ESP32 toolchain (slow, once).

## Already done before T00 (T00 must not redo or overwrite)
`git init` (branch `main`), `docs/TASKS.md`, `docs/PLAN.md`, this `CLAUDE.md` (it already contains
section 8, adapted; T00 may append, never replace), `.gitignore`, `.gitattributes`,
`.venv/` with Python 3.12 and all section 5.9 libs + PlatformIO 6.2.0, Docker images pulled.
T00 still creates everything else in its Owns list (`pyproject.toml`, `Makefile`, layout, contracts...).

## Commands (Makefile targets from section 7.3, created by T00)
`make setup` (venv + `pip install -e .[dev]`), `make lint`, `make test` (unit + contract, offline),
`make test-int` (needs `make up`), `make up` / `make down`, `make app-up`, `make sim` / `make sim-fast`,
`make sim-external`, `make twin`, `make recorder`, `make calibrate`, `make experiments`, `make flows`,
`make fw-build`, `make fw-pack`, `make bridge-on` / `make bridge-off`, `make figures`, `make demo`.

## Services (docker compose, T05)
Mosquitto 1883/9001 · InfluxDB 2.10 on 8086 (org `course`, bucket `greenhouse`) · Grafana 3000 ·
Node-RED 1880 (dashboard at `/dashboard`). MQTT topics: `course/${TEAM_ID}/greenhouse/...` (section 5.4).

## After each task
Give the user: what was built (simple Egyptian Arabic, technical terms in English), the verify
result, 5 examiner questions with short answers, and the suggested commit message.
