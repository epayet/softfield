---
id: f313-01-real-attempt-number
milestone: f313-attempt-1-of-3-the-last
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/developer_job.py
tests:
  - tests/runner/test_developer_job.py
---

### Goal
A developer attempt's job row carries the ticket's real attempt number, so the bar reads "attempt 3 of 3, the last" and never "attempt 1 of 3, the last".

### Context
Read D1 in `.softfield/cards/f313-attempt-1-of-3-the-last.md`, then `_develop` in `runner/developer_job.py` (its `record_start` call) and `next_number` in `runner/session.py`. `runner/**` is protected: tests first. Follow the direction tests in `tests/runner/test_developer_job.py` (search `"last-attempt"`: one gives roles `developer, developer, direction, last-attempt`).
- Today the row's `attempt` is `next_number(s, task.id, "local")`, a count of this runner session's jobs for the ticket. A last attempt that runs in a new session after its direction (f199-02-strip on 2026-11-26: attempts 1 and 2 in run 1244, the last in run 1263, log `opencode-3.jsonl`) is written as attempt 1; an attempt after an interruption the same way.
- The loop's own `attempt` (`range(rec.attempts + 1, …)`) is already right: it names the log (`opencode-3.jsonl`) and `in_flight`.
- `factory_dashboard/overview.py` `attempt_words` reads the row's `attempt`; it needs no change.

### Done when
- `_develop` records its row with `attempt=attempt`, the number its log and `in_flight` carry; a refused agent's rerun of the same attempt keeps that number
- a ticket whose two attempts ran in one session and whose last attempt runs in a fresh session after its direction writes the last-attempt row with attempt 3 (with `max_attempts` 3)
- an attempt in one session still writes 1, 2, 3, as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
