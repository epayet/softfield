---
id: f446-05-plant-box-tests-to-coming
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 3
max_diff: 4000                      # a move counts its lines twice: removed and added
depends_on: [f446-04-away-own-module]
commands: [cp, sed -i]
files:
  - tests/factory_dashboard/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_proposal.py
---

### Goal
The tests of the Plant box and of Coming join `tests/factory_dashboard/test_coming.py`, and those of the review page's key points join `tests/factory_dashboard/test_proposal.py`; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8). F143 D2 (`.softfield/cards/f143-split-test-planning-py-by-page.md`) already sends a browser test of the Plant box to `tests/factory_dashboard/test_coming.py`; later tickets added theirs to `tests/factory_dashboard/test_planning.py`.
- To `tests/factory_dashboard/test_coming.py`: "Coming group (f6-20)" helpers it alone uses, "a waiting plant is edited or cancelled from Coming (F14)", "Coming sits under the box (f198)", "text boxes grow with what is typed (f82-01)", "Coming says which reply the lead is writing (F84)", "one button set (f81-03)" (the Plant box's own), and "a pressed button shows it is sending (F98 D1)".
- To `tests/factory_dashboard/test_proposal.py`: "F37: key points on a proposal's review page link and name numbers (f37-03)".
- Staying: every test of the desk's groups, its polls and its counts, though Coming shows on the same page.
- D4: `tests/factory_dashboard/test_coming.py` imports many helpers from `tests/factory_dashboard/test_planning.py` already; one that only the moved tests use moves with them.
- D6 if the file passes under 4,000 lines (about 3,650); it does with f446-06 otherwise.

### Done when
- each test named above is in its new file, none renamed or edited beyond imports and patch targets
- the folder's tests count the same before and after
- `tests/factory_dashboard/test_planning.py` is off `over_limit` if it is at or under 4,000 lines
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
