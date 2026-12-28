---
id: f296-06-milestones-open-on-harvested
milestone: f296-show-each-milestone-s-net-code
difficulty: 3
depends_on:
  - f440-08-milestones-short-keys
agent: developer
files:
  - factory_dashboard/milestones.py
  - factory_dashboard/templates/milestones.html
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
The Milestones page opens on the harvested milestones, latest first, and folds the others under them, so the board's "more harvested" link leads to harvested cards.

### Context
Read D7 in `.softfield/cards/f296-show-each-milestone-s-net-code.md`. The picture to build is Proposed under "/milestones" in `.softfield/cards/f296-mockup/harvested-first.html`; its column order and its phone layout are the next ticket's, not this one's.
- `milestone_rows` in `factory_dashboard/milestones.py` already sorts done milestones last, by end date, latest first. Harvested means status `done`, as `_milestone_stage` in `factory_dashboard/board.py` says.
- For the closed fold follow `<details id="archived" class="panel details-section">` in `factory_dashboard/templates/planning.html`; its styles exist.
- Both tables draw their rows from one macro in `factory_dashboard/templates/milestones.html`.
- `all=1` in the address is how F440's lists show every row (D3 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`).
- Several tests read the order of the whole page (`test_milestones_groups_and_sorts_correctly`): the order inside each group stays, only the harvested group moves to the top.

### Done when
- the first panel, "Harvested", lists the 30 latest done milestones, latest first, and its heading says how many of how many
- with more than 30, a line under the table links to the same page with `all=1`, keeping the project, and that page lists them all; with 30 or fewer there is no such line
- the harvested table has no Status column; the other one keeps it
- a closed fold, "Not harvested", says its count and holds every other milestone in today's order; with nothing harvested it is open and the first panel says "Nothing harvested yet."
- the four trend charts are unchanged and come after both
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2507
gate_failures: []
tokens: 6211238
```
