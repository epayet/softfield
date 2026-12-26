---
id: f445-02-runs-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 5
max_diff: 7000                      # a move counts its lines twice: removed and added
depends_on: [f445-01-claude-job-own-module]
commands: [cp, sed -i]
files:
  - runner/session.py
  - runner/runs.py
  - runner/claude_job.py
  - runner/loop.py
  - runner/milestone.py
  - runner/bench.py
  - runner/cli.py
  - runner/requests.py
  - tests/runner/conftest.py
  - tests/runner/test_loop.py
  - tests/runner/test_cli.py
  - AGENTS.md
  - .softfield/project.toml
tests:
  - tests/runner/test_session.py
  - tests/runner/test_runs.py
  - tests/runner/test_bench.py
  - tests/runner/test_milestone.py
---

### Goal
A run's life (opening it, its heartbeat, the owner's skip, pause and Run this now stopping the job in hand, putting an interrupted job away, closing it) lives in `runner/runs.py`, with its tests in `tests/runner/test_runs.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9), and follow f445-01's commit.
- To move from `runner/session.py`: `def open_session`, `def close_session`, `def _start_run`, `def _finish_run`, `def end_open_runs`, `OPEN_RUNS`, `LIVE`, `def offer_missed_steps`, `def _resolve_reserve_parks`, `def _start_heartbeat`, `def _stop_heartbeat`, `HEARTBEAT_EVERY`; `def _recover` with its two `WIP_` messages; the skip, Run this now and pause sections from `SKIP` to the end of `def take_pause` (`def in_flight_key`, `def ask_skip`, `def serves`, `def asked_run_now`, `def take_run_now`, `def set_asked_now`, `def _ask_again`), `def settle_skip` and `def put_away_skipped`.
- What stays, the job modules or `runner/claude_job.py` using it: `class Session`, `def to_main`, `def _end_in_flight`, `def _free_branch`, `SKIPPED_CAUSE`, `def _metrics_failed`, `def _record`, `def _queue_parked`, `def sync_tickets`, `def sync_cards`, and `LOOK_EVERY`, which `def _sleep` reads too.
- D4: tests patch `HEARTBEAT_EVERY`, `OPEN_RUNS`, `offer_missed_steps` and `end_open_runs` on `session`: they patch them on `runs` now. `LOOK_EVERY`, `now` and `_queue_parked` stay patched on `session`, so `runner/runs.py` reads them as `session.LOOK_EVERY` and so on. `open_session` and `close_session` stay patched on `loop`.
- `runner/requests.py` reads `SKIP`, `RUN_NOW`, `SKIP_ENDED`, `PAUSE_PROJECT` and `RESUME_PROJECT` as `session.X`: from `runs` now. Grep `factory_dashboard/` for the moved names too.
- D6: the imports of `runner.milestone` and `runner.requests` inside `open_session` and `offer_missed_steps` move with them (2 for `runner/runs.py`); `close_session` imports `runner/claude_job.py` at the top again. `runner/session.py`'s count goes from 4 to 1.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- D8, and item 1 of `AGENTS.md` names `runner/runs.py` among the runner's edges.

### Done when
- `runner/runs.py` holds a run's life; no job module, `runner/waits.py`, `runner/claude_job.py` or `runner/session.py` imports it
- the tests about it are in `tests/runner/test_runs.py`, none renamed or edited beyond imports and patch targets
- `[checks.imports_in_functions]` counts one import fewer in total than before
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` or `class` beside `runner/session.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
