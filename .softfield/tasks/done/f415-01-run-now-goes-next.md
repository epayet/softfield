---
id: f415-01-run-now-goes-next
milestone: f415-on-any-row-of-the-queue
difficulty: 6
depends_on: []
files:
  - runner/requests.py
  - runner/session.py
  - runner/loop.py
  - runner/dispatch.py
  - runner/metrics.py
  - factory_dashboard/requests.py
  - factory_dashboard/queue.py
  - docs/workflow.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_session.py
  - tests/runner/test_requests.py
  - tests/runner/test_dispatch.py
  - tests/factory_dashboard/test_queue.py
agent: lead
area: factory
---

## Goal
The owner's `run_now` request stops the job in hand as a skip does and makes the row it names the next job to start, whichever project it is in, once, with the board's order untouched.

## Context
- Read `.softfield/cards/f415-on-any-row-of-the-queue.md`: Decisions D1–D5 and D8, and "Found while planning".
- The skip it builds on: `take_skips`, `ask_skip`, `_decide_skip`, `put_away_skipped` and `to_main` in `runner/session.py`; `skippable` in `runner/loop.py`; its decisions in `.softfield/cards/f381-i-want-the-ability-to-skip.md`.
- The pick: `project_round`, `work_queue`, `choose_ticket`, `run_projects` and `_queue_due_review` in `runner/loop.py`; `picked_why` and `group` in `runner/dispatch.py`.
- The stored plan: `latest_queue_plan` in `runner/metrics.py`; its lines carry each row's project, kind, subject, group and waits.
- A new request kind is listed in `runner/requests.py`, in `KINDS` of `factory_dashboard/requests.py` and in `WAY` of `factory_dashboard/queue.py`, where a test wants every kind: "Run now · {subject}", "it goes next, once", joins the line. The button is ticket 02's.
- Test it through `project_round` with two projects, not only one project's `work_queue`: F381's main fault passed its tests because they ran one project alone.

## Done when
- `run_now` is a request kind: subject a row's key (a ticket's id, or `kind · subject` for a queued job), no value. It stays open until the pick that starts its row, then is answered.
- While a skippable job runs, an open `run_now` of any project stops it at the running session's next heartbeat, its work put away as a skip puts it away: no attempt counted, a Claude session kept, the run going on.
- The named row is the next job to start: before every project's fast lane, planner replies and queued jobs, for a row of the same project and of another one. No other job starts in between.
- When that job ends, the stopped job is at its own place in the line, not passed over once more, and `.softfield/order.txt` hasn't changed.
- A ticket, a planner reply, a checkpoint, a last attempt and a due review can each be named; a due review with no queued row yet is queued for it.
- A lead ticket over Claude's pace or past a mark starts; at Claude's real limit it doesn't.
- A row the stored plan says can't go stops nothing: the request is answered with what the row waits for. One that can't go by the pick is answered the same way, and the line goes on in its order.
- During a milestone's review, or once a result is going to main, nothing is cut: the request stays open and its row goes first at the next pick.
- A `run_now` for the job in hand is answered "it runs already" and stops nothing. With two open, the newest wins and the older is answered "another row was asked for since".
- While the owner's pause holds the factory it waits, open, for the resume.
- The job it starts keeps "you pressed Run this now" as its reason in `jobs.picked_why`.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
