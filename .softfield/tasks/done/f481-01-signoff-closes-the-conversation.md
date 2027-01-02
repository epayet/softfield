---
id: f481-01-signoff-closes-the-conversation
milestone: f481-signing-a-card-off-also-closes
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/threads.py
  - runner/requests.py
tests:
  - tests/runner/test_threads.py
---

### Goal
When the runner applies the owner's Sign off, it also archives the card's conversation if nothing in it waits for them.

### Context
Read `.softfield/cards/f481-signing-a-card-off-also-closes.md`: D1 to D4 are what this ticket builds.
- `runner/requests.py`: `_apply` handles a `signoff` request through `owner.signoff`; `apply_requests` calls `_close_if_settled` after a worked approval. The request's `created` is when the owner pressed.
- `runner/threads.py`: the new function goes beside `_close_if_settled`, which is the example to follow. `_latest` and `_settled` read the proposals, `_resolve_items` clears the notice.
- `runner/metrics.py`: `find_thread`, `planner_messages`, `open_jobs`, `set_thread_archived`. A planner job's subject is `<thread>#<id>`.
- A lead message with `job_id` set and `points` NULL is a reply that failed or couldn't be read; one with neither is the runner's own note, which asks nothing.
- `tests/runner/test_threads.py` has the helpers for a thread, a request and a pick; `_milestone` in `tests/runner/test_owner.py` makes a card that can be signed off.
- Compare times as datetimes, not as text.

### Done when
- a sign-off on a card whose conversation ends with a lead's reply that asks nothing archives it with the reason `signed off`, resolves its `planning` item, and adds no message to it
- the same holds when the last message is the runner's own note, and when every proposal of the latest set is settled
- the conversation stays open, its item too, in each of these: the last message is the owner's; a `planner` job about the thread is queued; the last lead message has a `question` point, with options or without; a proposal of the latest set is open or sent back, even when a later reply lists none; the last message was written after the request's `created`; the last message is a job's reply with no points stored
- a card with no conversation, or one archived already, signs off as today, and an archived one keeps its reason and time
- a refused sign-off (work left) leaves the conversation open
- an error while closing the conversation leaves the request's result as `signed off <key>`, and the pick's lines say the conversation stayed open
- a message sent after the sign-off opens the conversation again
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
