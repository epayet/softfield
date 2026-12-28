---
id: f457-02-job-said-on-the-desk
milestone: f457-when-a-lead-ticket-is-blocked
area: factory
difficulty: 4
depends_on: [f457-01-keep-the-jobs-last-words, f446-06-blocked-own-module]
files:
  - factory_dashboard/blocked.py
  - factory_dashboard/coming.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_blocked.py
---

### Goal
On the desk, a blocked ticket whose job left its last words shows them under the ticket's name, in a plate headed "The job said".

### Context
Read D5 in `.softfield/cards/f457-when-a-lead-ticket-is-blocked.md`. The picture to build is the desk in the Proposed half of `.softfield/cards/f457-mockup/job-said.html`: copy its `job-said` markup and CSS.
- The `blocked` owner item's text is one line (`<ticket> blocked: <reason> · N tickets wait behind it`), then, when the job left words, a newline and the words on one line.
- `BlockedFacts` and `get_blocked_info` in `factory_dashboard/blocked.py` read it: add a `said` field (None when there is no second line) to every `BlockedFacts` they return, and keep `reason` to the first line.
- `DeskItem` in `factory_dashboard/coming.py` carries the facts to the page: add `said` beside `fix_card`.
- In `factory_dashboard/templates/planning.html`, the plate goes in the `blocked-ticket` article, between the link and the lead's fix. `blockedOnItsWay` in the same file hides the fix when a button is pressed: hide this plate there too.
- Use the ink and rule tokens only: the plate is not a status.

### Done when
- with an item "f9-01-x blocked: the lead ticket changed nothing · 2 tickets wait behind it", a newline and "I changed nothing: the page is gone.", the ticket's row says "the lead ticket changed nothing · 2 tickets wait behind it" and, in its own plate, "The job said" and "I changed nothing: the page is gone."
- the words appear once in that row, and not in its link
- the plate shows both while the lead is reading the block and once its fix is there
- words with `<b>` in them show as typed
- a blocked item with no second line has no plate and looks as today
- pressing Try again, Set aside or Approve the lead's fix hides the plate at once
- at 390 px wide, a long word in the plate wraps and the page doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1619
gate_failures: []
tokens: 3581646
```
