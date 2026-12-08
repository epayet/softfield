---
id: f359-06-exact-thread-edit-tests
milestone: f359-i-can-only-edit-ideas-i
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f359-i-can-only-edit-ideas-i-F2
tests_only: true
---

### Goal
Make the thread's edit-again tests exact again, and cover two edits open at once.

### Context
- `tests/factory_dashboard/test_thread.py`: f359-02 loosened three tests from exact text to `in` checks: `test_an_edit_on_its_way_shows_edit_and_cancel_and_holds_the_edited_text` and `test_an_edit_the_runner_will_refuse_keeps_the_messages_words` (were `_text(changed).endswith(...)`), and `test_edit_then_save_posts_a_change_and_the_message_shows_it_at_once` (was `_lines(message)[1:] == [...]`). The code is right; the checks no longer catch a line out of order or shown twice.
- `test_a_second_edit_replaces_the_first_and_stays_editable` finishes the first change before sending the second, so it never has two edits open at once, the case the runner applies in order (F359 D4). Keep the first change open in it.

### Done when
- the three tests assert the message's text and lines exactly again, in order, with the Edit and Cancel it buttons that now show
- the second-edit test has two open changes on one message and checks that the later one's text and comments show, its box holds that text, and its status polls the later change
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 5764
gate_failures: ['task-tests', 'stopped']
tokens: 4064376
```
