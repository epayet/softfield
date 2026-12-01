---
id: f294-01-sonnet-for-hard-developer-tickets
milestone: f294-this-was-a-suggestion-card-is
agent: lead
difficulty: 6
depends_on: []
files:
  - runner/router.py
  - runner/developer_job.py
  - runner/dispatch.py
  - runner/session.py
  - runner/loop.py
tests:
  - tests/runner/test_router.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_loop.py
---

### Goal
A developer ticket's attempt 3 takes the place in the queue the Opus direction had. It parks while Claude is held, and otherwise runs as Sonnet's job, the first cloud agent `[roles] last-attempt` lists. It runs under Claude's own limits only, even while lead tickets wait.

### Context
Read "How a developer ticket runs" and items 2–4 of ADR 58 in `.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md`, and D1, D2 in `.softfield/cards/f294-this-was-a-suggestion-card-is.md`. Then read `route`, `_developer` and `_lead_first` in `runner/router.py`; in `runner/developer_job.py`, `route_developer`, `needs_direction`, `_queue_direction`, `give_direction`, `_park_direction` and the attempt loop (search `_queue_direction(s, task`); and `DIRECTION` in `runner/dispatch.py` with its uses in `runner/session.py` and `runner/loop.py`. `runner/**` is protected: tests first.
- `[roles] last-attempt` lists only Qwen on this machine today: with that list, attempt 3 still waits in the queue, and then runs on Qwen.
- Leave `give_direction` and the direction prompts in place but unused; f294-03 removes them.
- A queued row whose kind is `direction` (from before this change) is read as `last-attempt`.

### Done when
- `route("last-attempt", Ticket("t", 3), 3, [sonnet, qwen], …, failed=qwen.id, lead_ready=True, five_hour_cap=0.5)` with Sonnet's 5-hour window at 70% routes to Sonnet, whatever the ratings, and its reason says it takes attempt 3 in the direction's place
- the same with Sonnet refused by `allowance.answer` (Claude's real limit) routes to Qwen
- a ticket whose second attempt failed with `needs_direction` true queues one `last-attempt` row and no `direction` row; when that row runs, it calls no direction and runs attempt 3 as Sonnet's job (`role` last-attempt, `agent` claude-sonnet) on the branch with `prompts.RETRY`
- with `claude_hold` not None when the row's turn comes, the row parks until the hold ends, and the ticket waits
- with `needs_direction` false, attempt 3 runs on Qwen at once, as today
- a failed Sonnet attempt 3 escalates as a failed last attempt does, and a passed one merges with `merged_by` claude-sonnet
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
