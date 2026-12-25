---
id: f437-01-claude-takes-developer-tickets-with-room
milestone: f437-i-think-we-already-have-logic
agent: lead
difficulty: 5
depends_on: []
commands: [rm .softfield/tasks/later/f4-13-sonnet-step-up.md]
files:
  - runner/allowance.py
  - runner/waits.py
  - runner/router.py
  - runner/developer_job.py
  - runner/loop.py
  - docs/workflow.md
tests:
  - tests/runner/test_allowance.py
  - tests/runner/test_router.py
  - tests/runner/test_loop.py
---

### Goal
While Claude's week has room to spare, a developer ticket's attempts 1 and 2 go to the agents `[roles] last-attempt` lists (Sonnet, then Qwen), even with lead tickets ready.

### Context
Read `.softfield/adr/66-claude-takes-developer-tickets-when-it-has-room.md` and D1 to D4 in `.softfield/cards/f437-i-think-we-already-have-logic.md`. Then `pace_line`, `in_sweep` and `lead_hold` in `runner/allowance.py`; `_pick_windows` and `_windows_now` in `runner/waits.py`; `_last_attempt` in `runner/router.py`; `route_developer` in `runner/developer_job.py`; `only_claude_develops` and `_sentence` in `runner/loop.py`. Tests first: `runner/` is protected.
- `waits.claude_room(cfg, windows, at)` is the one place that answers; f437-02 calls it from the dashboard. It must not import `runner/loop.py`, which imports it.
- The job's recorded role stays `developer`. Only its candidates and its reason change.
- `_last_attempt` already skips an agent that refused this attempt and falls to local; its words "in the direction's place" are wrong for attempts 1 and 2.
- In `docs/workflow.md`, the rule to amend is "Lead work first" under "Claude's allowance".
- Delete `.softfield/tasks/later/f4-13-sonnet-step-up.md`: ADR 66 replaces it.

### Done when
- with the week at 11%, its pace line at 47%, the 5-hour window at 59% and a lead ticket ready, attempt 1 of a developer ticket runs on Sonnet with role `developer`, and its routing reason says Claude has room and "36 points under today's pace"
- at exactly 15 points under the line there is room; at 14 there is none, and Qwen takes the attempt as today
- in the week's last 10%, 85% used is room and 86% is not
- past the 5-hour window's 75% there is no room, unless that window's switch is on; at 100% of either window, or with one resting or a job parked for a limit, there is none whatever the switches
- with no reading of the week, with no Claude agent in `last-attempt`, or where only Claude develops, `claude_room` is None and routing is as today
- attempt 2 goes to Sonnet when there is room, whoever failed attempt 1; attempt 3 is routed as today
- when Sonnet's attempt is refused by a limit, Qwen takes the same attempt
- a lead ticket and a developer ticket keep the board's order with room
- with room and nothing else driving the order, the plan's sentence reads "Your board's order; Claude has room, so it takes developer tickets too"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
