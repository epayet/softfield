---
id: f447-09-plates-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-08-field-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/markup.py
  - factory_dashboard/plates.py
  - factory_dashboard/card.py
  - factory_dashboard/sheet.py
  - factory_dashboard/queries.py
  - factory_dashboard/memory.py
  - factory_dashboard/thread.py
  - factory_dashboard/reports.py
  - .softfield/project.toml
tests:
  - tests/factory_dashboard/test_markup.py
  - tests/factory_dashboard/test_plates.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_sheet.py
---

### Goal
An idea's plate, a memory line's plate and the lead's text that holds them are drawn in `factory_dashboard/plates.py`, with their tests in `tests/factory_dashboard/test_plates.py`; every page draws the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8), and follow f447-08's commit.
- To move from `factory_dashboard/markup.py`: `def _to_html` and `_LIST_LINE`. `def inline_html` stays: the templates' filters read it, and it needs nothing.
- From `factory_dashboard/card.py`: `def memory_plate`, `def memory_vals`, `def _memory_file`, `def ask_thread`, `def _asked_state`, `def _only_one`, `def _thread_href`, `def _source_href`, `def source_link`, `def _plate_lines`, with `_CARD_WORDS` and `_REPORT_WORDS`.
- From `factory_dashboard/sheet.py`: `class Idea`, `REPORT_IDEA`, `def idea_source`, `def _source_line`, `def idea_vals`, `def idea_plate`. `def _factory_project` goes to `factory_dashboard/queries.py`: the plates and three pages read it.
- The new module takes `GENERAL` from `runner/planner.py` and imports no page, nor `factory_dashboard/coming.py`.
- The two imports inside `_to_html` go, and `factory_dashboard/markup.py` leaves the table. `factory_dashboard/reports.py` keeps its imports inside functions for now, pointed at the new module where the name moved: f447-11 removes them. It can't import the new module at its top yet (the plates import `runner/planner.py`, which reaches `runner/prompts.py`, which imports it back), and its count must not rise: it imports `queries` at its top already, so `_factory_project` needs no import of its own.
- Then D8.

### Done when
- `factory_dashboard/plates.py` holds those functions and imports none of `factory_dashboard/card.py`, `factory_dashboard/sheet.py` and `factory_dashboard/reports.py`
- the table's total is at least 2 lower
- the tests that call the moved functions are in `tests/factory_dashboard/test_plates.py`, none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
