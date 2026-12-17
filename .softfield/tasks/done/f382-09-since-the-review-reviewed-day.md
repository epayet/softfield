---
id: f382-09-since-the-review-reviewed-day
milestone: f382-on-a-planning-signoff-page-if
difficulty: 2
depends_on: [f382-08-since-the-review-first-sentence]
files:
- factory_dashboard/thread.py
- factory_dashboard/templates/thread.html
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f382-on-a-planning-signoff-page-if-F3
---

### Goal
The "Since the review" plate's header says when the review ended in local time, with its day when that wasn't today, instead of always "reviewed today HH:MM" in the server's zone.

### Context
- `factory_dashboard/thread.py`: `since_review` writes `reviewed today {…astimezone(now.tzinfo):%H:%M}` twice. F180 was reviewed on 2026-12-10 and on 2026-12-17 its plate still says "reviewed today 07:52"; and `now` is UTC, while the plate's lines use the `local` filter (`factory_dashboard/queries.py`, `local`).
- Keep `SinceReview.reviewed` as the stored time and format it in `factory_dashboard/templates/thread.html` with the `local` filter, as the lines' times are: "reviewed today 07:52" on the same local day as now, else "reviewed 10 Dec 07:52". One place says it, not two.
- Tests: `test_a_ripe_cards_plate_lists_what_came_since_the_review_above_the_steps` and `test_with_nothing_since_the_review_the_plate_says_it_waits` in `tests/factory_dashboard/test_thread.py` match "reviewed today"; add a review that ended days before `NOW`. Run the clock test with `TZ` set to a zone other than UTC (the engineering rule: store UTC, show local).

### Done when
- a review that ended earlier today, local time, reads "reviewed today HH:MM" in local time
- a review that ended on an earlier day reads "reviewed <day> <month> HH:MM"
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1626
gate_failures: []
tokens: 2547022
```
