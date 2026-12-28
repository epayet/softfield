---
id: f296-07-code-lines-readable-on-a-phone
milestone: f296-show-each-milestone-s-net-code
difficulty: 2
depends_on:
  - f296-06-milestones-open-on-harvested
agent: developer
files:
  - factory_dashboard/templates/milestones.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
On the Milestones page, Code lines and Claude $ sit right after the title, and a phone shows them without scrolling sideways.

### Context
Read D8 in `.softfield/cards/f296-show-each-milestone-s-net-code.md`. The picture to build is Proposed under "/milestones" in `.softfield/cards/f296-mockup/harvested-first.html`.
- The columns are in `factory_dashboard/templates/milestones.html`. Under 640 px the lesser ones are hidden by the stylesheet, not left out of the page; `@media (max-width: 639px)` is the width `factory_dashboard/static/dashboard.css` uses.
- `tests/factory_dashboard/test_agents.py` measures a table at 390 px wide in a browser: follow it. The tests in `tests/factory_dashboard/test_milestones.py` that read a cell by its number move with the columns.

### Done when
- the harvested table's columns are Key, Title, Code lines, Claude $, Net $, Merged, First time, Escalations, Review rounds; the other table has the same with Status after Title
- at 390 px wide, measured in a browser with a title of 70 characters, the harvested table shows Key, Title, Code lines and Claude $ only, and neither it nor the page scrolls sideways
- at 1,280 px wide every column shows
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 1943
gate_failures: ['stopped', 'no-changes']
tokens: 2860905
```
