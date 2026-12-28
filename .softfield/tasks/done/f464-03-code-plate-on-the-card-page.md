---
id: f464-03-code-plate-on-the-card-page
milestone: f464-i-want-to-be-able-to-7
difficulty: 2
depends_on: [f464-02-code-fold-on-the-conversation]
files:
  - factory_dashboard/card.py
  - factory_dashboard/sheet.py
  - factory_dashboard/templates/milestone.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_card.py
---

### Goal
A reviewed card's page has a "Code" plate with its lines and commits, and "What it cost" no longer repeats the code lines.

### Context
The picture to build is Proposed in `.softfield/cards/f464-mockup/code-and-commits.html`, its second part (without the blue marks and notes). Read D4 to D6 in `.softfield/cards/f464-i-want-to-be-able-to-7.md`.
- f464-02 added `code_part` to `factory_dashboard/sheet.py` and the partial named code_part beside the other partials, which the conversation's fold includes. Use both as they are.
- `def milestone_detail` in `factory_dashboard/card.py` has the page's `repo` and full key.
- In `factory_dashboard/templates/milestone.html` the plate is a `card-plate` like How to test, after "Decisions made along the way" and before the Sign off section, only on a page with a review's sheet. Its header says "3 commits" in a `src`, as the `shots` section's does.
- What goes, on a page with a sheet: the `code_row()` call inside "What it cost", `milestone.code` in that fold's condition, and the "code +98 lines" that `def gists` in `factory_dashboard/sheet.py` adds, with the CSS only it used.
- **A card with no sheet yet keeps its "Code lines" row in Results.**

### Done when
- a reviewed card with counted tickets shows the plate with the same total, rows and links as its conversation's fold, above Sign off
- "What it cost" says its dollars only, closed and open; a card with counted lines and no cost, score or savings has no "What it cost" fold
- a reviewed card with nothing counted has no plate
- a card with no review yet still says "Code lines +92 −13, net +79" in its Results, and has no plate
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1920
gate_failures: []
tokens: 4034453
```
