---
id: f413-03-one-finish-for-claude-jobs
milestone: f413-clean-ups-from-reviews
agent: lead
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/session.py
  - runner/claude_job.py
  - runner/review_job.py
  - runner/waits.py
  - tests/runner/test_session.py
tests:
  - tests/runner/test_session.py
  - tests/runner/test_loop.py
---

### Goal
One function writes a finished Claude job to the database and checks for a new model, in place of three near-identical blocks.

### Context
- `.softfield/cards/f413-clean-ups-from-reviews.md`: "What I found" and D3.
- The three blocks, each a `_record(s, metrics.finish_job, …)` followed by `tell_new_model`: the end of `def call_claude` in `runner/claude_job.py`, `def _read_only_review` in `runner/review_job.py`, `def fresh_reading` in `runner/waits.py`.
- The new function is `finish_claude_job` in `runner/session.py`, beside `def tell_new_model`. It takes the session, the job row's id (None: it does nothing), the result and the outcome, and as optional keywords the note, the cached tokens and the log path. It uses `_tokens_in` and `_tokens_out`: Claude's usage has no reasoning tokens, so the numbers stay the same.
- **Keep what each caller stores today:** only `call_claude` passes the log path, and `_read_only_review` passes no cached tokens (Copilot reports none, and its row must stay empty rather than 0).
- Leave `_finish_attempt` alone: it stores other fields (see the card's "Ruled out").
- Tests: `test_a_lead_jobs_new_model_is_told_once`, `test_a_reviews_new_model_is_told` and `test_a_probes_new_model_is_told` in `tests/runner/test_session.py` already run all three callers.

### Done when
- `call_claude`, `_read_only_review` and `fresh_reading` call `finish_claude_job`, and none of them calls `metrics.finish_job` or `tell_new_model` itself (the calls that close a skipped or parked job stay as they are)
- imports the move leaves unused are gone
- a new test in `tests/runner/test_session.py` pins the row a read-only review writes (tokens in and out, dollars, steps, session, model, and cached tokens left empty) and the row a probe writes (the same, with its cached tokens); it passes on main too
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
