---
id: f382-10-since-the-review-waiting-place
milestone: f382-on-a-planning-signoff-page-if
difficulty: 3
depends_on: [f382-09-since-the-review-reviewed-day]
files:
- factory_dashboard/thread.py
- factory_dashboard/templates/thread.html
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f382-on-a-planning-signoff-page-if-F4
---

### Goal
An owner line on the "Since the review" plate that still waits for the lead also shows the thread's `next_reply` words (the lead's place in line), as the card's D2 and mock-up ask; and `since_review` loses the arguments it never reads.

### Context
- `factory_dashboard/thread.py`: `since_review` takes `next_reply` but never uses it, and takes `conn`, `project` and `thread` it doesn't read either; `_lead_proposals_since` takes `conn`, `project_id` and `thread` it doesn't read. Drop them and update the one caller in `thread_page`.
- D2 in `.softfield/cards/f382-on-a-planning-signoff-page-if.md`: "An owner message still waiting for the lead is a line too, dashed, with the thread's `next_reply` words." The mock-up is `.softfield/cards/f382-mockup/since-the-review.html`.
- `factory_dashboard/templates/thread.html`: the plate's `<li data-waiting>` line; put the words under the owner's quote in the line's muted mono, as the conversation's waiting message shows `next_reply`.
- Tests: extend `test_an_owner_line_still_waiting_is_dashed` in `tests/factory_dashboard/test_thread.py` to check the exact words in the waiting line, and that a line the lead already has carries none.

### Done when
- a waiting owner line shows the same `next_reply` words the conversation shows for that message
- an owner line the lead has answered shows no such words
- `since_review` and `_lead_proposals_since` take only what they read
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 256
gate_failures: ['task-tests']
tokens: 4061
```
