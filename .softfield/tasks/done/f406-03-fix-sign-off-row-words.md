---
id: f406-03-fix-sign-off-row-words
milestone: f406-the-desk-s-to-sign-off
difficulty: 3
depends_on: [f406-01-since-the-review-on-the-desk]
agent: developer
files:
  - factory_dashboard/planning.py
  - factory_dashboard/thread.py
tests:
  - tests/factory_dashboard/test_planning.py
finding: f406-01-since-the-review-on-the-desk-checkpoint-1
---

### Goal
A To sign off row keeps its proposals' words ("· 9 key points") beside "reviewed N ago · waits for your sign-off", and its `since` says "plan" for a plan.

### Context
Read D1 and D3 in `.softfield/cards/f406-the-desk-s-to-sign-off.md`; the first row of Proposed in `.softfield/cards/f406-mockup/sign-off-rows.html` shows the words wanted.
- `factory_dashboard/planning.py`: in `desk()`, `def _with_proposals` adds the proposals' words to a row ("· 9 key points", "· accept the ADR first"), then `def _since_the_review` runs and replaces the whole of `words`, so they are lost on every ripe row with a review time and a thread, with or without a `since`. D3 puts the step right after `def _ripe_takes_its_thread`.
- A row can still turn dashed after that place: `_with_proposals` dashes it when every proposal is on its way, and `_acted_on` in `factory_dashboard/coming.py` when a sign-off is asked. D3 gives `since` only to a row that is not on its way, and the next ticket draws whatever `since` holds.
- `factory_dashboard/thread.py`: `def _since_stands` writes "its replan …" in the short form whatever `p.kind` is; its long sentences already use the kind, and stay as they are.
- `factory_dashboard/thread.py`: `def card_since_review` orders messages by `m.at`, a string that carries the writer's own offset; `thread_page` orders by `m.id`. The latest lead message is read off that order.
- In `desk()`, the comment about the circular import stands over a call, with no import under it: the one inside `_since_the_review` is enough.
- Tests: `test_lead_reply_after_review_with_open_replan_shows_replan_waits` in `tests/factory_dashboard/test_planning.py` builds a ripe card with a replan; its proposal has no `key_points`, which is why the loss went unseen.

### Done when
- a ripe card whose lead replied after its review with a replan of 2 key points has the words "reviewed 4 h ago · waits for your sign-off · 2 key points", whole, and `since` "2 h ago · its replan waits for your approval", whole
- a ripe card whose proposals came before its review keeps their key points in its words too, with no `since`
- with a plan in place of the replan, `since` ends "its plan waits for your approval" while it is open, and "its plan was approved: new tickets come first" once approved; a replan still says "its replan …"
- a ripe row on its way has no `since`: once its sign-off is asked, and once every proposal is on its way
- the card's plate on its thread shows the same sentences as before
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2786
gate_failures: []
tokens: 5766296
```
