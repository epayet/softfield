---
id: f333-05-fix-star-on-the-desk-tests
milestone: f333-i-would-like-to-star-or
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
finding: f333-i-would-like-to-star-or-P3855-3, f333-i-would-like-to-star-or-P3855-4,
  f333-i-would-like-to-star-or-P3855-5
tests_only: true
---

### Goal
Fix 3 checkpoint findings on f333-02-star-on-the-desk-and-thread's tests: Open-request test misses effective grouping, rose state and newest-request behavior; Thread open-request test does not cover off or newest-request precedence; Queue tests only describe pending text, not starred reply rows

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f333-02-star-on-the-desk-and-thread.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f333-i-would-like-to-star-or-P3855-3, should-fix: in `tests/factory_dashboard/test_planning.py`, line 3662.
- f333-i-would-like-to-star-or-P3855-4, should-fix: in `tests/factory_dashboard/test_thread.py`, line 3741.
- f333-i-would-like-to-star-or-P3855-5, should-fix: in `tests/factory_dashboard/test_queue.py`, line 938.

### Finding
f333-i-would-like-to-star-or-P3855-3: Open-request test misses effective grouping, rose state and newest-request behavior
> `test_an_open_star_request_shows_dashed` checks only the dashed class. It must also verify that a pending `on` moves the row into the effective starred partition with the stamp and rose state, that pending `off` removes it from starred state and grouping, and that the newest open request wins over older and stored state.

f333-i-would-like-to-star-or-P3855-4: Thread open-request test does not cover off or newest-request precedence
> `test_an_open_star_request_shows_dashed` only creates `on` and checks `asked` plus pressed state. It does not verify that open `off` overrides a stored star, or that the newest open request wins over older requests. Card D3 requires both the fallback and newest-open behavior.

f333-i-would-like-to-star-or-P3855-5: Queue tests only describe pending text, not starred reply rows
> `test_a_star_says_star_or_unstar_and_links_to_its_thread` checks pending-request wording and links, but no test checks that a stored-star planning row in `/queue` renders `★`, or that identically keyed cards in separate projects are starred independently. Ticket f333-02 requires the Queue page's starred reply rows show `★`, and D2 limits stars within a project.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1369
gate_failures: []
tokens: 2883598
```
