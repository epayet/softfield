---
id: f450-02-approve-with-a-note-in-the-runner
milestone: f450-the-send-back-with-a-note
difficulty: 6
depends_on: []
files:
  - runner/planner.py
  - runner/planner_job.py
  - runner/prompts.py
  - runner/requests.py
  - runner/approvals.py
  - runner/threads.py
  - runner/notify.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_planner_job.py
  - tests/runner/test_requests.py
  - tests/runner/test_approvals.py
  - tests/runner/test_threads.py
  - tests/runner/test_notify.py
agent: lead
---

## Goal
A `send_back` whose value has `"approve": true` is worked into the plan by the lead, and the runner then approves the plan unless it needs the owner (ADR 67). Nothing visible yet: no button sends it.

## Context
- Read `.softfield/adr/67-approve-with-a-note.md` and Decisions D2–D4 in `.softfield/cards/f450-the-send-back-with-a-note.md`, which name the constants.
- The path to follow is "Plant and build": `builds` and `BUILD` in `runner/planner.py`; `PLANNER_BUILD` in `runner/prompts.py` and `planner.prompt`; `_Said`, `_said`, `build_hold` and the end of `run_planner` in `runner/planner_job.py`; `_approve_plan` and `_built` in `runner/approvals.py`; `_close_if_settled` in `runner/threads.py`, with its caller in `runner/requests.py`, which picks "on its own" or "by the owner"; `built_message` in `runner/notify.py`.
- `_send_back` in `runner/threads.py` turns the request into a `plan_message` with `planner.sent_back`'s words.
- **The runner's line must not start with `approvals.BUILT`:** `built_cards` in `factory_dashboard/board.py` marks such a card "planted to build". The card's `requests.NOTED` goes beside it, as `approvals.NOTED`: F445 moved the approvals.

## Done when
- `planner.approves(value)` is true only for a readable value with `"approve": true`.
- `_send_back` with `approve` queues a message whose value keeps `"approve": true` and whose text starts with `planner.APPROVED_WITH_WORDS`, then the comments by key point and the note. Without it, the message is as today.
- The planner's prompt for such a message carries `prompts.PLANNER_APPROVED`: change only what the owner's words ask, in the drafts, the tickets and the mock-up; ask no `question` and give no `choice`; say as a point what can't be done as asked; answer a question on the thread; what needs an ADR is drafted as one. Any other message's prompt is unchanged.
- After an ok reply with drafts and no hold: one `approve_plan` request valued `with-note`, and no desk item.
- For each of `build_hold`'s reasons: no request, and a desk item starting with `planner.NOTE_ITEM` and ending "· held for you: " and the reason.
- Applied at the next pick, the approval is as plain: the card goes last, the thread has the runner line "Approved with your note", its closing line matches `SETTLED_NOTE`, the thread is archived and one notification goes. `built_cards` doesn't list the card.
- Refused (a ticket failing pre-flight): main unchanged, and the desk item starts with `planner.NOTE_ITEM` and gives the reason.
- A later message on the thread without `approve` adds no request.
- A failed lead job approves nothing, and the desk says to send it again.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
