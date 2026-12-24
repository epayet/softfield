---
id: f342-08-thread-since-own-module
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 3
max_diff: 2500                      # a move counts its lines twice: removed and added
depends_on: [f342-04-thread-proposals-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/thread_since.py
  - factory_dashboard/thread.py
  - factory_dashboard/planning.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread_since.py
---

### Goal
The since-the-review plate on a thread lives in its own module, `factory_dashboard/thread_since.py`, with its tests in `tests/factory_dashboard/test_thread_since.py`; nothing it does changes.

### Context
Read the Decisions in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md` (D1–D5, D7), and f342-04's commit (`git log -3 --stat`), which moved the thread's proposals out the same way.
- Move from `factory_dashboard/thread.py`: `class SinceLine`, `def _cut_words`, `class SinceReview`, `def since_review`, `def _lead_proposals_since`, `def _since_stands`, `def _reply_proposals`, `def _replaced`. They use `Message` from f342-07's module (`factory_dashboard.thread_messages`), and `Proposal`, `REPLACED`, `_has_proposals`, `_listing`, `_since` and `_state` from f342-04's (`factory_dashboard.thread_proposals`).
- Move from `tests/factory_dashboard/test_thread.py`: `def _say_on_m4` to `test_the_since_plate_fits_a_phone`, inclusive and in the file's order (now in `tests/factory_dashboard/test_thread_since.py`), with their helpers (`_plate_lines`, `_since_m4`, `_plate`, `_stands`). The star tests after them stay.
- A helper that a test left in `test_thread.py` also uses stays there, and the new test file imports it; `test_thread.py` imports nothing from the new one.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- Then D5: Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each moved name and point them at the new files.
- F406 has merged since this was planned: `def card_since_review` in `factory_dashboard/thread.py` belongs to the same move (it calls `since_review` and `_reply_proposals`), and `def _since_the_review` in `factory_dashboard/planning.py` imports it from `factory_dashboard.thread` inside the function. Its tests are in `tests/factory_dashboard/test_planning.py` and stay there.
- If a listed name turns out to be needed on both sides, put it where the imports still run one way (D3), and say so in your final message: that is no reason to stop.

### Done when
- the moved tests pass in `tests/factory_dashboard/test_thread_since.py`, none renamed or edited beyond its imports, and every test left in `tests/factory_dashboard/test_thread.py` passes
- `factory_dashboard/thread_since.py` doesn't import `factory_dashboard/thread.py`
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
