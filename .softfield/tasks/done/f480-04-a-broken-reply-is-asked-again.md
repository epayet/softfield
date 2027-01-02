---
id: f480-04-a-broken-reply-is-asked-again
milestone: f480-the-planning-timing-slider-when-lead
area: runner
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/planner.py
  - runner/planner_job.py
  - runner/prompts.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_planner_job.py
---

### Goal
A fault in the lead's json block no longer reaches the owner as raw text: the runner reads what has one clear meaning, and asks the lead once to send the reply again for the rest.

### Context
Read D7 to D9 in `.softfield/cards/f480-the-planning-timing-slider-when-lead.md`.
- `parse_reply` in `runner/planner.py` drops every point and proposal for one fault. `_kind` there refuses a key point that is flagged and `info`: it is read as `attention` instead, and stored so.
- For every other fault `Reply.note` says what is wrong. `run_planner` and `run_setup` in `runner/planner_job.py` both call `parse_reply`: one function serves both and does the asking.
- The example is `_repair_ticket` in `runner/lead_job.py`: one more turn of the same session, with `give_up=True`. Its prompt, `TICKET_REPAIR_PROMPT`, shows the tone; the new one goes in `runner/prompts.py`, names the fault, and asks for the whole reply again with nothing else changed.
- The turn runs after the drafts are committed and main is checked out, before the merges. It may edit nothing and run no command. It goes to the agent that wrote the reply (`s.last_agent`), since the session is that agent's. With no session id there is nothing to ask.
- `call_claude` sets `s.last_job_id`: the stored message keeps the id of the job that wrote the reply, not the repair's.

### Done when
- a flagged `info` key point is stored as `attention`, and the rest of the block is read; no second turn runs
- a block that isn't JSON (a trailing comma), one with a proposal without `key_points`, and a reply with no block each get one more turn, whose prompt holds the fault; when that reply reads, its points, proposals and title are what the thread stores, with no note
- when the second reply is broken too, or its job fails or meets a usage limit, the first reply is stored with its note, as today, and no third turn runs
- a reply that reads gets no second turn
- a "Plant and build" message whose second reply reads is approved as if the first had been read
- the setup's reply gets the same turn
- the session report says when a reply was asked for again, and why
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
