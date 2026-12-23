---
id: f406-02-since-line-on-the-row
milestone: f406-the-desk-s-to-sign-off
difficulty: 2
depends_on: [f406-01-since-the-review-on-the-desk, f406-03-fix-sign-off-row-words]
agent: developer
files:
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
On /planning, a To sign off row whose lead replied since the review shows it on a line of its own, so the owner knows before opening the card.

### Context
Read `.softfield/cards/f406-the-desk-s-to-sign-off.md` (D4) and build Proposed in `.softfield/cards/f406-mockup/sign-off-rows.html`: the "Since the review" line. Its dashed green outlines and notes belong to the mock-up, not the page.
- `factory_dashboard/templates/planning.html`: the desk's row link (`class="desk-item"`) draws, when `item.since` is set, between `desk-title` and `desk-words`: the tag "Since the review", then "the lead replied" in its own span, then `item.since` ("2.1 h ago · its replan waits for your approval").
- `factory_dashboard/static/dashboard.css`: `.desk-since` beside the other `.desk-*` rules, from the existing tokens only: the striped tag uses `--stripe`, "the lead replied" `--opus` as `.thread-page .message .stamp.lead` does. No status colour (good, warn, fail).

### Done when
- a ripe row with `since` shows "Since the review · the lead replied" and its words between the title and the row's words
- a row without `since` draws no such line
- no horizontal scroll at 390 px
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 940
gate_failures: []
tokens: 1430031
```
