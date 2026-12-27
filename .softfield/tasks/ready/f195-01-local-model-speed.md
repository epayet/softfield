---
id: f195-01-local-model-speed
milestone: f195-i-ve-reduced-the-context-window
difficulty: 6
depends_on: []
agent: lead
files:
  - runner/local_model.py
  - runner/developer_job.py
  - runner/ticket_checks.py
  - runner/loop.py
  - runner/metrics.py
tests:
  - tests/runner/test_local_model.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_loop.py
  - tests/runner/test_metrics.py
---

### Goal
A local model writing far below its normal speed, or one that doesn't answer, holds its tickets until it recovers, without spending an attempt or Claude.

### Context
Read "What real tickets showed since" and D1 to D4 in `.softfield/cards/f195-i-ve-reduced-the-context-window.md`, then `warmup` in `runner/local_model.py`; `_develop` (its warm-up and `_check_context`), the attempt loop of `run_task` in `runner/developer_job.py`; `waits_for_main` in `runner/ticket_checks.py`; and in `runner/loop.py`, the skipped set beside `waits_for_main`, `_idle_line`, `_held` and the pick around `_next_task`. `f70c0845` made a failed warm-up go ahead with the attempt (the `except` in `_develop`); this ticket replaces that, and `test_a_failed_warm_up_costs_no_run_and_the_attempt_goes_ahead` in `tests/runner/test_developer_job.py` changes with it.

### Done when
- a short generation after the warm-up, with a prompt of about 4,000 tokens that starts with a fresh nonce, records reading and writing speed in `local_readings`; `warmup` keeps its signature
- either speed below a third of its normal holds tickets the router would send to a local agent; lead tickets and tickets for a cloud agent still run; no direction or escalation is queued for them
- a clogged reading doesn't join the normal, and with fewer than three good readings a slow speed holds nothing
- a clog found before attempt 2 or 3 hands the ticket back: its attempt isn't counted, its branch stays, and the last attempt's direction isn't asked for
- while clogged it measures again at most once every 5 minutes, and a normal speed lets the tickets go, with nothing for the owner to do
- a failed warm-up, for each error the current test lists, holds them the same way, stops no run and records its error text; an out-of-memory error is told apart
- a load that works holds nothing, even if its log has a memory error
- a clogged reading keeps `nvidia-smi`'s memory by process, and a machine without `nvidia-smi` still holds
- the idle line says how many tickets wait for the local model
- no request changes LM Studio's context or offload settings
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
