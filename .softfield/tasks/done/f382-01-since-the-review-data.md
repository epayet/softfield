---
id: f382-01-since-the-review-data
milestone: f382-on-a-planning-signoff-page-if
difficulty: 3
depends_on: []
agent: developer
files:
  - factory_dashboard/planning.py
  - factory_dashboard/thread.py
tests:
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
A card's thread knows what happened since its review: the messages after it, the drafts they brought, and whether the sign-off still stands, ready for the page to draw.

### Context
Read `.softfield/cards/f382-on-a-planning-signoff-page-if.md` (D1, D2, D3). The picture it serves is `.softfield/cards/f382-mockup/since-the-review.html` (built by f382-02, not here).
- `_ripe` in `factory_dashboard/planning.py` holds the query for when a card's review ended (the latest ended `review` job of its milestone). Move it into `reviewed_at(conn, project, key)` there and have `_ripe` call it (D1): one rule, one place.
- `factory_dashboard/thread.py`: `_review`, `_messages`, `_proposals` and `Proposal` give the parts; `thread_page` builds the waiting owner messages and `next_reply`. Add `SinceLine`, `SinceReview` and `since_review(...)` as D2 names them, and pass `since_review` to the template as `since` (None when D2 says no plate). Compare times with `_when`, as the file does.
- For the drafts of a lead reply after the review, use the same state the strip shows (`proposal_state`, `APPROVED`, `OPEN`), each as a `Proposal`.

### Done when
- `_ripe` reads its time through `reviewed_at`, and the desk's "reviewed N ago" is unchanged
- a card with a review, not signed off, and no message after the review gives `SinceReview` with no lines and D3's "Nothing since the review" words
- an owner message then a lead reply with a replan after the review give two lines, oldest first, the reply's line listing the replan as open, and D3's open-replan words
- a lead reply with no proposals gives D3's "answer only" words; an owner message still waiting gives a dashed line and D3's waiting words
- messages before the review, and a card with no review or already signed off, give none
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2526
gate_failures: []
tokens: 6612465
```
