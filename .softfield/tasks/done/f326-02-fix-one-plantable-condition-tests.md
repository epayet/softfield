---
id: f326-02-fix-one-plantable-condition-tests
milestone: f326-simpler-factory-dashboard-templates-partials-idea
area: factory
difficulty: 1
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f326-simpler-factory-dashboard-templates-partials-idea-P3078-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f326-01-one-plantable-condition's tests: The planted-state test does not verify the plate's displayed content.

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f326-01-one-plantable-condition.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f326-simpler-factory-dashboard-templates-partials-idea-P3078-1, should-fix: in `tests/factory_dashboard/test_thread.py`, line 1356.

### Finding
f326-simpler-factory-dashboard-templates-partials-idea-P3078-1: The planted-state test does not verify the plate's displayed content.
> test_a_planted_idea_links_to_its_card_with_no_buttons asserts the heading, a project-bearing link, and no buttons, but never checks "Planted · open its thread ›" or the exact link text/card label. test_a_planted_plate_shows_no_edit_first only checks removed strings and does not verify the planted link content; the tests should check the complete planted link and label while confirming edit controls are absent.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 447
gate_failures: []
tokens: 335068
```
