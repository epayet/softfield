---
id: f411-01-drop-the-repeated-change-tag-test
milestone: f411-simpler-in-tests-factory-dashboard-test-2
difficulty: 1
depends_on: []
tests_only: true
area: factory
files:
  - tests/factory_dashboard/test_queue.py
tests:
  - tests/factory_dashboard/test_queue.py
---

### Goal
`tests/factory_dashboard/test_queue.py` checks once, not twice, that a change request marks the row it changes and has no row of its own.

### Context
- Remove the whole function `test_change_tag_marks_target_and_disappears` from `tests/factory_dashboard/test_queue.py`. It sits just above the comment `# --- Skip on Working now (F381 D5)`, which stays, with two blank lines before it.
- `test_an_edit_and_a_cancel_mark_the_row_they_change_and_have_none_of_their_own`, in the same file, already checks the same thing and more: an edit gives `changed`, a cancel gives `cancelling`, and an untouched row has no mark. Leave it as it is.
- Every import and helper the removed test uses is still used by other tests in the file: remove no import.

### Done when
- `tests/factory_dashboard/test_queue.py` no longer contains `test_change_tag_marks_target_and_disappears`
- every other test in the file is unchanged and passes
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 379
gate_failures: []
tokens: 108775
```
