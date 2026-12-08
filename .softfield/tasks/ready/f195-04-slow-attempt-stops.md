---
id: f195-04-slow-attempt-stops
milestone: f195-i-ve-reduced-the-context-window
difficulty: 5
depends_on: [f195-01-local-model-speed]
agent: lead
files:
  - runner/local_model.py
  - runner/developer_job.py
  - runner/metrics.py
  - runner/backfill.py
tests:
  - tests/runner/test_local_model.py
  - tests/runner/test_loop.py
  - tests/runner/test_metrics.py
---

### Goal
A local attempt whose model turns slow while it runs is stopped within minutes as "model slow", isn't counted, and starts the hold f195-01 built; every local job keeps its own reading and writing speed.

### Context
Read "What f350-01 showed", D2, D5 and D7 in `.softfield/cards/f195-i-ve-reduced-the-context-window.md`, then `stuck`, `STOP_REASONS`, `lost_reading` and `run_opencode` in `runner/local_model.py`, and how f195-01 hands a clogged ticket back in `_develop` and `run_task` in `runner/developer_job.py`. A real slow stream to build a test from: `.softfield/var/runs/20261205-135327/f350-01-planted-to-build-on-the-board/opencode-1.jsonl` (two steps; 15,519 then 31,374 prompt tokens; the second step started 621 seconds after the first ended, and wrote 275 tokens in about 32 seconds). Copy the lines the test needs into the test; the runs folder isn't in the repo.

### Done when
- `step_speeds(lines)` gives each finished step's reading speed (prompt tokens not read from cache over the wait since the previous step's end) and writing speed (output and reasoning tokens over the step's own time); on f350-01's two steps it gives about 50 reading and 8.5 writing for the second
- `stuck` returns `STOP_SLOW` from minute 3 when the finished steps read or write below a third of the model's normal, or when one step has waited longer than its prompt would take at a third of normal reading; never before minute 3, and never with fewer than three good readings in the normal
- an attempt stopped as `STOP_SLOW` is handed back as f195-01 hands back a clog: not counted, branch kept, no direction or escalation, a `local_readings` row with both speeds and the ticket, and the hold begins
- a healthy stream at normal speed, and one with a long step at normal reading speed for its prompt, are not stopped
- `jobs` gets `read_per_s` and `write_per_s`, filled for each local job from its log at the end; `runner/backfill.py` fills older jobs from their logs, where the log is still on disk, and leaves the rest empty
- the 20-minute no-edit stop still works as before
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
