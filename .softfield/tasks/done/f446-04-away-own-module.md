---
id: f446-04-away-own-module
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 5000                      # a move counts its lines twice: removed and added
depends_on: [f446-03-meters-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/queries.py
  - factory_dashboard/away.py
  - factory_dashboard/overview.py
  - tests/factory_dashboard/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_away.py
  - tests/factory_dashboard/test_queries.py
---

### Goal
What happened While you were away is counted in `factory_dashboard/away.py`, with its tests in `tests/factory_dashboard/test_away.py`; the Overview shows the same.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8), and follow f446-03's commit.
- To move from `factory_dashboard/queries.py`: `class AwayTicket`, `class Away`, `def away`, `def away_every`, `class AwayCard`, `def _short_agent`, `def _times`, `def _needed_more`, `def _rough_text`, `def away_cards`. `def display_name` sits among them and stays: other pages use it.
- The new module imports `factory_dashboard/queries.py`, never the reverse. The routes `def overview` and `def away_partial` stay in `factory_dashboard/overview.py` and call the new module.
- Tests to move from `tests/factory_dashboard/test_overview.py`: the sections "away (f3-21)", "away cards (f298-04)" and "F132-03: away every project", with their helpers, and the test of the lines between the card rows. From `tests/factory_dashboard/test_queries.py`: the section "away_every (f132-03)".
- Not moved: the live queue's tests, which sit between two of those sections.
- D6: the Overview's test file lands at about 3,500 lines and leaves `over_limit`. D7: `.softfield/developer.md` names `queries.away` and `write_away`.

### Done when
- `factory_dashboard/away.py` holds those functions, and `factory_dashboard/queries.py` doesn't import it
- their tests are in `tests/factory_dashboard/test_away.py`, none renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- `tests/factory_dashboard/test_overview.py` is under 4,000 lines and off `over_limit`
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
