---
id: f342-07-thread-messages-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 3
max_diff: 3500                      # a move counts its lines twice: removed and added
depends_on: [f342-03-card-page-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/thread_messages.py
  - factory_dashboard/thread.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread_messages.py
---

### Goal
A thread's messages (what one is, the lead's points, their links) live in their own module, `factory_dashboard/thread_messages.py`, with their tests in `tests/factory_dashboard/test_thread_messages.py`; nothing they do changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5, D7), and f342-02's commit (`git log --grep "F342: sheet own module" --stat`), which moved the thread's review out the same way. This goes first of the thread's three moves because the other two need `Message`.
- Move from `factory_dashboard/thread.py`: `IN_SHORT_MAX`, `class Message`, `def _messages`, `def _names`, `_POINT_WORDS`, `def _point_links`. `def thread_page` stays whole, the waiting messages it builds included, and imports what it uses.
- Move from `tests/factory_dashboard/test_thread.py`, with the helpers and constants only they use:
  - `test_a_fixture_reply_with_7_points_shows_each_point` to `test_the_in_short_plate_stays_in_place_on_a_phone`
  - `test_an_open_plan_message_request_shows_sent_with_dashed_border` to `test_an_open_send_back_shows_as_the_owner_waiting_message`
  - `test_the_latest_exchange_comes_first_and_the_older_messages_fold_newest_first` to `test_a_thread_with_one_message_has_no_earlier`
  - the section `# --- a waiting message is edited or cancelled on its thread (f14-03)`, up to and including `test_a_message_change_that_isnt_stored_leaves_the_editor_open`
  - the section `# --- every number the lead writes links to what it names (F37 D2, D3)`, up to and including `test_a_named_number_fits_a_phone`
  - `test_a_reply_with_a_remember_point_shows_the_memory_plate_inside_that_point` to `test_a_remember_point_with_non_memory_action_shows_action_without_plate`
- Each range is inclusive, in the file's order. A helper that a test left in `test_thread.py` also uses (`_said`, `_dashed_links` and `_COUNT_READS` are) stays there, and the new test file imports it; `test_thread.py` imports nothing from the new one.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.
- If a listed name turns out to be needed on both sides, put it where the imports still run one way (D3), and say so in your final message: that is no reason to stop.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_thread_messages.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_thread.py` passes
- `factory_dashboard/thread_messages.py` doesn't import `factory_dashboard/thread.py`
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
