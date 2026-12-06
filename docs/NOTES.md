# Build notes (append-only; one section per task)

Each task appends: decisions where the spec was silent, Windows adaptations, the Verify result, open issues,
and any `CONTRACT-CHANGE REQUEST`.

## T00: Repo bootstrap and contracts (2026-12-06)
- Decisions:
  - Windows-native (Git Bash + GNU make 4.4); Makefile picks `.venv/Scripts` vs `.venv/bin` and `py -3.12` vs `python3`.
  - `make setup` also copies `.env.example` to `.env` if missing. Local `.env` has a random `TEAM_ID` (gh-xxxxxx).
  - Schemas: `cmd` allows an optional `decision` object (twin commands carry `decision.reason`, 6.5);
    `state.last_cmd` may be `null` before the first command; `alarm.severity` ∈ info|warn|crit; `alarm.src` ∈ edge|twin.
  - `contracts/edge_logic.md` pins details 6.6 leaves open: safety order, pump trip at ≥ 30 s measured from turn-on
    with the requested pump reset, lockout ends at ts ≥ trip+60 s, grow uses the UTC hour and has no edge dwell,
    null temp holds fan/heater rule requests, default boot mode `rule`. 24 executable scenario rows (E01..E24).
  - Extra unit test `tests/unit/test_common.py` for settings/topics/clock/ids.
  - `platformio==6.2.0` added to the `dev` extra so `make setup` gives `pio`.
- Verify: `make setup && make test && ghdt-twin && ghdt-sim` → 37 passed; both scripts print "not implemented" and exit 0;
  all 5 console scripts installed; `ruff check src tests` clean.
- Open issues: none.
