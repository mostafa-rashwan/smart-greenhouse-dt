---
name: greenhouse-task
description: Implement one task (T00 to T15) of the Smart Greenhouse Digital Twin from docs/TASKS.md, end to end - read only that task and the Part D contracts it cites, plan, build, run its Verify command, fix until green, log to docs/NOTES.md, then explain it in simple Arabic with 5 examiner Q&A and a commit message. Use whenever the user says "implement T05", "do task T03", "next task", "continue TXX", or pastes an error from a task's verify run.
---

# Greenhouse task runner

You implement exactly **one** task from `docs/TASKS.md` per session. The spec is complete; do not
ask clarifying questions. `CLAUDE.md` holds the project rules and the Windows notes: follow them.

## 1. Locate the task (cheap reads only)
1. Task ID from the user. If they said "next task", run `git log --oneline -20` and
   `grep -n "^## T" docs/NOTES.md` to see what's done, then pick the next one in the order
   T00, T01..T05, T06..T09, T10..T15 whose dependencies (TASKS.md "Parallelism map") are done.
   Tell the user which one you picked.
2. `grep -n "^### " docs/TASKS.md` to get line numbers. Read with offset/limit:
   - Part A rules (lines ~17 to 31),
   - your task section (from its `### TXX` heading to the next `---`),
   - only the Part D sections the task cites (e.g. 5.4, 5.5, 6.6). Nothing else.
3. Check dependencies exist on disk (e.g. T06 needs `src/ghdt/plant/` and `src/ghdt/twin/model.py`).
   If one is missing, stop and tell the user which task to run first.
4. For code you consume, read the **interface**, not the implementation:
   `src/ghdt/common/interfaces.py`, `contracts/schemas/*.schema.json`, `contracts/*.md`,
   function signatures (`grep -n "^def \|^class " file`).

## 2. Plan (short, in your head or a TodoWrite list)
- List the files in the task's **Owns** list. These are the only files you may create or edit.
  Exception: appending to `docs/NOTES.md`. If you need a change outside them, log a
  `CONTRACT-CHANGE REQUEST` in NOTES.md and work around it.
- Map each numbered Step and each Acceptance bullet to a file and a test.

## 3. Build
- Python 3.12, type hints, docstrings on public functions, plain-English header comment at the top
  of every module (what it does and why). Keep functions small and readable: the team must explain
  this code in an oral exam, so prefer clarity over cleverness.
- Numbers (thresholds, pins, params, topic names, field names) come from Part D verbatim. Never invent
  a payload field; validate payloads with `ghdt.common.schemas.validate` where the task produces them.
- Respect the isolation rule: twin/calib-fit/calib-evaluate/KPI code never touches `ghdt.plant`,
  `truth_params.yaml` or `sim/truth`.
- Tests: offline, seeded, fast (whole `make test` < 60 s). Put them where the task says.

## 4. Verify (mandatory before saying "done")
1. `source .venv/Scripts/activate` (Git Bash) or call `.venv/Scripts/python -m ...` directly.
2. Run `ruff check` on the files you touched, then the task's **Verify** command exactly.
   Windows adaptations (log each one in NOTES.md):
   - `mosquitto_sub ...` → `docker compose exec -T mosquitto mosquitto_sub ...`
   - `cmd &` background + `sleep`: fine in Git Bash; long-running services go in the background with
     a `timeout`, never block the session.
   - Verify needs `make up`: check `docker info` first; if Docker isn't running, tell the user to start
     Docker Desktop rather than skipping.
3. On failure: read the error, fix the root cause in your own files, re-run. Don't weaken a test or a
   contract to pass. After 3 failed attempts on the same error, stop and report it with the full output.
4. Also run `make test` (once it exists) so you don't break earlier tasks.

## 5. Log and hand over
1. Append to `docs/NOTES.md`:
   ```
   ## TXX: <title> (<date>)
   - Decisions: ...
   - Windows adaptations: ...
   - Verify: `<command>` → <pass summary, key numbers e.g. rmse_h>
   - Open issues: ... (or none)
   ```
2. `git status` to confirm only owned files changed. If Verify passed, commit them on `main` (rule 7
   of TASKS.md) with `TXX: <short summary>`. If it failed, don't commit; report what's left.
3. Reply to the user in **Egyptian Arabic** (technical terms stay in English), in this shape:
   - **اتعمل إيه:** 3 to 6 bullets, simple, what each file does and how it fits the data flow.
   - **نتيجة الـ Verify:** pass/fail + the key numbers.
   - **5 أسئلة ممكن الدكتور يسألها:** each with a 1 to 3 line answer, focused on the *why*
     (design choices, equations, contracts, limitations of simulation per Part D section 4).
   - **الـ Commit:** hash + message (or why it wasn't committed).
   - **التاسك الجاية:** the next task ID and its one-line goal, and remind them to `/clear` first.

## Hard rules
- One task per session. Never start the next task on your own.
- Never touch another task's files, `contracts/**` or `src/ghdt/common/**` after T00.
- Never read `docs/PLAN.md` or `docs/TASKS.md` in full.
- Never push, never commit `.env` or `.venv/`.
