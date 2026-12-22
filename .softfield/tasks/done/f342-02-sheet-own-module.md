---
id: f342-02-sheet-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 4
max_diff: 4500                      # a move counts its lines twice: removed and added
depends_on: [f342-01-markup-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/sheet.py
  - factory_dashboard/milestones.py
  - factory_dashboard/thread.py
  - factory_dashboard/app.py
  - factory_dashboard/markup.py
  - factory_dashboard/memory.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
A review's sheet, wherever it shows (the card's page and the thread), lives in its own module, `factory_dashboard/sheet.py`, with its tests in `tests/factory_dashboard/test_sheet.py`; nothing it does changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5), and f342-01's commit (`git log -1 --stat`), which moved the markup module out the same way.
- Move from `factory_dashboard/milestones.py`: `class Idea`, `def idea_vals`, `def idea_plate`, `def asks_nothing`, `class Gists`, `def gists` (its `MilestoneDetail` and `Grown` hints under `TYPE_CHECKING`), `class CaughtRow`, `def _caught`, `class SpendRow`, `def _milestone_spend`, `def review_ideas` and the helpers only these use (`_items`, `_plural`, `_outcome`, `_spend_label`, `_factory_project`, `_same_text`, `_sent_words`, `_update_idea_state` and their constants).
- Move from `factory_dashboard/thread.py`: `class Review`, `def _review` and `_SHEET`. `milestones.py`'s lazy import of `_review` becomes a plain import from `sheet.py`.
- Move to `tests/factory_dashboard/test_sheet.py`: from `tests/factory_dashboard/test_milestones.py` the sections `# --- review_ideas (f164-02)` and `# --- f216-02: caught, spend` (its `_to_html` tests went in f342-01), `test_spend_includes_pre_review_label` and `# --- F321: idea_vals`; from `tests/factory_dashboard/test_thread.py` the sections `# --- a finished card shows its review, and Sign off (F50)`, `# --- a review's ideas are plates, with Plant (F164 D4, D5)` and `# --- F327`, with their helpers.
- `_to_html` in `factory_dashboard/markup.py` draws the plates, so it imports `idea_plate` and `memory_plate` lazily from `factory_dashboard/milestones.py` (and `Idea` under `TYPE_CHECKING`): point these, and `factory_dashboard/memory.py`'s imports, at wherever this move puts each name. `memory_plate` isn't in the list below; if `markup.py` can only reach a plate by importing back from `sheet.py`, keep that import lazy and say so in your final message (D3).
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_sheet.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_milestones.py` and `tests/factory_dashboard/test_thread.py` passes
- `factory_dashboard/sheet.py` imports neither `milestones.py` nor `thread.py` outside `TYPE_CHECKING`
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
