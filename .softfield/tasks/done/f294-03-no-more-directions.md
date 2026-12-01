---
id: f294-03-no-more-directions
milestone: f294-this-was-a-suggestion-card-is
agent: lead
difficulty: 3
depends_on:
  - f294-01-sonnet-for-hard-developer-tickets
files:
  - runner/developer_job.py
  - runner/prompts.py
tests:
  - tests/runner/test_developer_job.py
---

### Goal
Opus no longer writes directions, and a direction no longer repairs its ticket. What a direction needs to reach Qwen stays, for Copilot's last-resort direction (f294-06).

### Context
Read item 5 of ADR 58 in `.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md` and D3 in `.softfield/cards/f294-this-was-a-suggestion-card-is.md`, which lists what goes and what stays. Then read `give_direction` in `runner/developer_job.py` and `DIRECTION` in `runner/prompts.py`. After f294-01, `give_direction` is no longer called. `runner/**` is protected: tests first.
- Keep `prompts.DIRECTED`, `split_reset`, the advice file's name, `State.directions` and `directions_per_task`.

### Done when
- `give_direction` and its tests are gone, and nothing in `runner/` calls Claude for a role `direction`
- no code reads a `ticket.md` from a ticket's logs or rewrites a ticket file from a direction
- `prompts.DIRECTED` and `split_reset` still pass their existing tests
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
