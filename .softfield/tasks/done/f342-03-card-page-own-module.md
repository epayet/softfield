---
id: f342-03-card-page-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 4
max_diff: 4500                      # a move counts its lines twice: removed and added
depends_on: [f342-02-sheet-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/card.py
  - factory_dashboard/milestones.py
  - factory_dashboard/thread.py
  - factory_dashboard/app.py
  - factory_dashboard/sheet.py
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_card.py
---

### Goal
A card's page (`/milestones/{key}`) lives in its own module, `factory_dashboard/card.py`, with its tests in `tests/factory_dashboard/test_card.py`; `factory_dashboard/milestones.py` keeps the list (`/milestones`) only, and nothing either does changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5), and f342-01's and f342-02's commits (`git log -2 --stat`), which moved two parts the same way.
- Move from `factory_dashboard/milestones.py` everything the card's page uses and the list doesn't: `class AboutDoc`, `def read_card_doc`, `class TicketRow`, `def ticket_rows`, `class Grown`, `def how_it_grew`, `class MilestoneDetail`, `def get_milestone_detail`, `class ReserveLever`, `def _reserve_lever`, the shots (`class ShotsPanel`, `def shots_panel`, `def milestone_shot`, their helpers) and `def milestone_detail`, with a `router` of its own included in `factory_dashboard/app.py`. Move `def _note` from `factory_dashboard/thread.py` beside `read_card_doc`; `thread.py` imports it from `card.py` (D3), and the lazy import of it goes.
- Move to `tests/factory_dashboard/test_card.py` every test of `/milestones/<key>` in `tests/factory_dashboard/test_milestones.py`: from `test_milestone_detail_answers_200` to the end of `# --- the card's page "What it's about" (f158-01)`, `# --- the card's fast lane lever`, `# --- a review's ideas are plates in place on the milestone page`, and `# --- f216-03: the page once its review is written` (its `_to_html` and `inline_html` tests went in f342-01), with their fixtures and helpers. The list's tests, `test_get_milestones_calls_trends_once` and the savings test stay.
- `factory_dashboard/sheet.py` names `MilestoneDetail` and `Grown` under `TYPE_CHECKING`: point that import at `card.py`. `memory_plate` and its helpers stayed in `milestones.py` (f342-02), and the list doesn't use them.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_card.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_milestones.py` passes
- `factory_dashboard/milestones.py` imports none of `card.py`, `sheet.py`, `markup.py` or `thread.py`, and `card.py` doesn't import `thread.py`
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
