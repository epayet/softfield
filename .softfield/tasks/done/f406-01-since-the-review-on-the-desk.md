---
id: f406-01-since-the-review-on-the-desk
milestone: f406-the-desk-s-to-sign-off
difficulty: 3
depends_on: []
agent: developer
files:
  - factory_dashboard/thread.py
  - factory_dashboard/planning.py
  - factory_dashboard/coming.py
tests:
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
The desk's To sign off row knows when the lead replied since the card's review and whether the sign-off still stands, from the same since-the-review rule as the card's plate.

### Context
Read `.softfield/cards/f406-the-desk-s-to-sign-off.md` (D1, D2, D3, D5). The picture it serves is `.softfield/cards/f406-mockup/sign-off-rows.html` (drawn by f406-02, not here).
- `factory_dashboard/thread.py`: `SinceReview`, `since_review` and `_since_stands` (F382). Add `brief` to `SinceReview` and have `_since_stands` give both texts from its one first-match rule (D1); the sentences the plate shows stay as they are. Add `card_since_review(...)` (D2) from `reviewed_at`, `_messages`, `_proposals` and `_reply_proposals`, loading the thread's rows as `thread_page` does.
- `factory_dashboard/coming.py`: `DeskItem` gains `since` (D3).
- `factory_dashboard/planning.py`: `desk()`, `_ripe`, `_ripe_takes_its_thread`. Import `card_since_review` inside the function that uses it, with a comment, as `def milestone_detail` in `factory_dashboard/card.py` imports from planning.py.
- `tests/factory_dashboard/test_planning.py` has `test_the_lead_replied_shows_solid_row_with_reply_words`: its `m4` card has no review job, so it keeps today's words (D3); `f1` has one. Build the new cases the same way, with a review job and messages before and after it.

### Done when
- a ripe card whose lead replied after its review, with no drafts, has `since` "N ago · an answer only; the review stands" (the page adds "the lead replied") and words starting "reviewed N ago"
- a lead reply after the review listing an open replan gives "… · its replan waits for your approval"
- a ripe card whose only lead reply came before its review has no `since`, and words "reviewed N ago · waits for your sign-off"
- a row whose message waits for the lead stays on its way, "being revised", with no `since`
- a ripe card with no review time keeps "the lead replied N ago · reviewed, waits for your sign-off"
- the card's plate on its thread shows the same sentences as before
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 2866
gate_failures: ['stopped', 'stopped']
tokens: 2870022
```
