---
id: f382-08-since-the-review-first-sentence
milestone: f382-on-a-planning-signoff-page-if
difficulty: 3
depends_on: []
files:
- factory_dashboard/thread.py
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f382-on-a-planning-signoff-page-if-F2
---

### Goal
On the "Since the review" plate, a lead line shows the reply's first sentence and every line cut at 120 characters ends in "…", instead of the first 120 characters cut mid-word.

### Context
- `factory_dashboard/thread.py`: `since_review` builds each `SinceLine` with `msg.text[:120]`. On F180 the owner's line ends "an edit butt" and the lead's "I also planned what you asked", both cut mid-word with no mark.
- The card's D2 (`.softfield/cards/f382-on-a-planning-signoff-page-if.md`): `words` is the owner's text or the lead's first sentence, cut at 120 characters. A sentence ends at ".", "!" or "?" followed by a space or the end; a reply with none is its whole text.
- Cut on a word boundary where there is one, and add "…" only when something was left out. One helper does it for both owners and leads.
- Tests: follow `test_a_ripe_cards_plate_lists_what_came_since_the_review_above_the_steps` in `tests/factory_dashboard/test_thread.py`, and use real-length words, like F180's 12:24 reply ("That suggestion is written in code terms, so I explain it below and recommend dropping it. I also planned what you asked for…"), not one short sentence.

### Done when
- a lead reply of several sentences shows only its first sentence, with no "…" when that sentence fits
- a first sentence or an owner message over 120 characters is cut at the last space before 120 and ends in "…"
- an owner message of 120 characters or fewer shows whole
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 3355
gate_failures: []
tokens: 3198374
```
