---
id: f342-01-markup-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 3
max_diff: 2000                      # a move counts its lines twice: removed and added
depends_on: []
commands: [cp, sed -i]
files:
  - factory_dashboard/markup.py
  - factory_dashboard/milestones.py
  - factory_dashboard/thread.py
  - factory_dashboard/app.py
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_markup.py
---

### Goal
The lead's text as HTML lives in its own module, `factory_dashboard/markup.py`, with its tests in `tests/factory_dashboard/test_markup.py`; nothing it does changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5). F143 split the planning room the same way: `.softfield/tasks/done/f143-03-thread-page-own-module.md` and its commit show the moves.
- Move from `factory_dashboard/milestones.py` to `factory_dashboard/markup.py`: `def inline_html`, `def _inline_markup`, `def _to_html` and the patterns only they use (`_LIST_LINE`, and `_ITEM` if nothing else uses it). `_to_html` takes `Idea`: import it from `milestones.py` for now (f342-02 moves it).
- Point `factory_dashboard/thread.py` and the lazy import in `factory_dashboard/app.py` (`inline_html`) at `markup.py`; app's becomes a plain import if that makes no cycle.
- Move to `tests/factory_dashboard/test_markup.py` every `test_to_html_*` and `test_inline_html_*` test in `tests/factory_dashboard/test_milestones.py`, each with its imports pointed at `markup.py`.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_markup.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_milestones.py` and `tests/factory_dashboard/test_thread.py` passes
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names `_to_html`, `inline_html` or a moved test beside `factory_dashboard/milestones.py` or `tests/factory_dashboard/test_milestones.py`
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
