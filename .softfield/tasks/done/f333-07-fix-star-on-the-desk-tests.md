---
id: f333-07-fix-star-on-the-desk-tests
milestone: f333-i-would-like-to-star-or
agent: lead
area: factory
difficulty: 4
depends_on: []
files:
- tests/factory_dashboard/test_planning.py
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_queue.py
tests:
- tests/factory_dashboard/test_planning.py
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_queue.py
finding: f333-i-would-like-to-star-or-C3866-1, f333-i-would-like-to-star-or-C3866-2,
  f333-i-would-like-to-star-or-C3866-3
tests_only: true
---

### Goal
Fix 3 checkpoint findings on f333-05-fix-star-on-the-desk-tests's tests: The open-on desk test still does not verify effective grouping and state.; The thread open-request test is not sufficient for effective precedence.; The cross-project Queue test does not use identically keyed cards.

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f333-05-fix-star-on-the-desk-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f333-i-would-like-to-star-or-C3866-1, should-fix: in `tests/factory_dashboard/test_planning.py`, line 3662.
- f333-i-would-like-to-star-or-C3866-2, should-fix: in `tests/factory_dashboard/test_thread.py`, line 3741.
- f333-i-would-like-to-star-or-C3866-3, should-fix: in `tests/factory_dashboard/test_queue.py`, line 972.

### Finding
f333-i-would-like-to-star-or-C3866-1: The open-on desk test still does not verify effective grouping and state.
> The test at this line only asserts that the button has the `asked` class. It does not itself prove that `on` moves the row into the starred partition, adds the stamp and rose state, or that an open `off` and newest request take precedence. Separate tests cover parts of this, but the named test remains presence-only for its dashed assertion.

f333-i-would-like-to-star-or-C3866-2: The thread open-request test is not sufficient for effective precedence.
> The original test at this line checks only an `on` request's dashed and pressed state. The later off and newest tests help, but the newest test inserts the older `on` before the newer `off`, so ID and timestamp order agree and it would not catch a wrong implementation that ignores `created`. It must construct conflicting timestamps and verify that the newest timestamp wins.

f333-i-would-like-to-star-or-C3866-3: The cross-project Queue test does not use identically keyed cards.
> This test stars `f199` in PROJECT, but its stored plan has `f199` only in PROJECT and `f279` in PROJECT, while its OTHER-project row is `m8`. It therefore does not prove that identical keys in separate projects are starred independently, even though the ticket explicitly requires that case.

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
