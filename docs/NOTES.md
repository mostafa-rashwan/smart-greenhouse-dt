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

## T01: Virtual greenhouse physics, weather and sensors (2026-12-06)
- Decisions:
  - Physics uses plain Python floats/tuples (no numpy in the inner loop): 24 h at 1-s RK4 steps takes ~1.3 s CPU.
  - Weather and inputs are held constant over each 1-s RK4 sub-step (zero-order hold); OU processes use the exact
    discrete update and start from their stationary distribution. Hour of day is UTC.
  - `soil_dry_multiplier` scales evapotranspiration `e_t`. `fan_effective=False` makes the plant ignore the fan.
  - Test (b) "rise 9.5 to 11.5 degC" is read as indoor excess over the frozen T_out after 6 h (got ~10.6 degC);
    measuring from the +2 degC initial state would contradict the 10.8 degC steady state in the 6.1 table.
  - Separate seeded RNG streams for weather and sensors (`default_rng([seed, k])`).
  - Extra: `Plant.env(reading)` builds the `sim/env` payload for mode B; `truth()["heater_h"]` = cumulative heater ON-hours.
- Verify: `pytest tests/unit -k plant -q` → .............                                                            [100%]; `from ghdt.plant.plant import Plant` OK; ruff clean.
- Open issues: with sun the soil dries ~2 to 3 %/h, so a 24 h run with no pump reaches 0 % (expected: the pump fixes it).
