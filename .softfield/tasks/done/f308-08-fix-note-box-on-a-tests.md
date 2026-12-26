---
id: f308-08-fix-note-box-on-a-tests
milestone: f308-when-an-adr-is-being-sent
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_proposal.py
tests:
- tests/factory_dashboard/test_proposal.py
finding: f294-this-was-a-suggestion-card-is-C3065-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f308-06-fix-note-box-on-a-phone's tests: The phone and folded-note tests miss several content and layout requirements.

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f308-06-fix-note-box-on-a-phone.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f294-this-was-a-suggestion-card-is-C3065-2, should-fix: in `tests/factory_dashboard/test_proposal.py`, line 1487.

### Finding
f294-this-was-a-suggestion-card-is-C3065-2: The phone and folded-note tests miss several content and layout requirements.
> test_on_a_phone_the_note_box_shows_its_label_and_its_font_is_at_least_16px does not import or call layout_problems, even though its docstring promises that requirement, and does not assert no horizontal scroll or that the box is a full-width own row. test_a_folded_note_with_words_shows_its_mark does not verify that Send back remains visible and labeled as today or that Approve plan is replaced; it also repeats the dot assertion instead of checking the missing content.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
