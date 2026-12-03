---
id: f321-01-build-plants-approve-themselves
milestone: f321-i-want-to-be-able-to-5
difficulty: 6
depends_on: []
files:
  - runner/requests.py
  - runner/planner.py
  - runner/planner_job.py
  - runner/prompts.py
  - runner/notify.py
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_planner.py
  - tests/runner/test_planner_job.py
  - tests/runner/test_notify.py
agent: lead
area: factory
---

## Goal
A plant sent with `"build": true` is planned by the lead and its plan approved by the runner on its own, unless the plan needs the owner (ADR 57).

## Context
- Read `.softfield/adr/57-plant-and-build.md` (items 1–5) and `.softfield/cards/f321-i-want-to-be-able-to-5.md`, Decisions D1–D4.
- The "ask" path to follow: `planner.asks` and `_plant_data` in `runner/planner.py`; `_plant` in `runner/requests.py`, which queues the thread's first message (`PLAN_MESSAGE`, finished through `_plan_message`).
- The reply and its owner item: `run_planner` in `runner/planner_job.py` (after `add_planner_message`, the `upsert_owner_item` and `session._notify`); `planner.message` reads a request's value.
- The approval: `_approve_plan` in `runner/requests.py` (the `value` check against `FIRST`); `APPROVE_PLAN`; `metrics.add_request` adds a request as the dashboard does.
- The brief: `prompts.PLANNER` in `runner/prompts.py` and `planner.prompt`.
- Notifications: `runner/notify.py`, `planner_message`.

## Done when
- `planner.builds(value)` is true for a plant or plan-message value with `"build": true`; a plant with `build` also asks the lead (as `"ask": true`).
- `_plant` with `{"text": …, "build": true}` queues the thread's first message with `"build": true` in its value.
- The planner prompt for a build message carries ADR 57 item 5's paragraph; a plain message's prompt is unchanged.
- After an ok reply to a build message with drafts on `plan/<card>` and no `merge` or `adr` proposal and no point with outcome `question`: an `approve_plan` request (subject the thread, value `build`) is added and no owner item.
- Each of: a note, a `merge` proposal, an `adr` proposal, a `question` point, no drafts: no request; the owner item as today, its text ending "· held for you: " and the reason (one test each).
- A second message on the same thread (no `build`) adds no request.
- `_approve_plan` with value `build` approves as plain; afterwards the thread's last runner line is "Approved on its own: you planted it to build" and a notification is sent. Refused (a ticket failing pre-flight): an owner item "The lead planned F…; approving it on its own didn't go through: " and the reason; main unchanged.
- Any other approval value is still refused.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
