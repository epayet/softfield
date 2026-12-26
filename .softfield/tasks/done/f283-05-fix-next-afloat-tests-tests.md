---
id: f283-05-fix-next-afloat-tests-tests
milestone: f283-the-current-planning-search-reloads-the
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_board.py
tests:
- tests/factory_dashboard/test_board.py
finding: f283-the-current-planning-search-reloads-the-C3406-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f283-04-fix-next-afloat-tests's tests: Plate navigation and clear tests do not verify the required behavior

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f283-04-fix-next-afloat-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f283-the-current-planning-search-reloads-the-C3406-1, blocking: in `tests/factory_dashboard/test_board.py`, line 3941.

### Finding
f283-the-current-planning-search-reloads-the-C3406-1: Plate navigation and clear tests do not verify the required behavior
> The plate round-trip test uses the board's #board-filter [data-next] via _next_to and never presses the plate's Next or Previous controls, so it does not verify 1st→2nd→3rd→1st or 1st→3rd via the plate. It also derives lit_keys from DOM order and accepts at least 3 instead of the exact three in _order(page, "planted") order, and does not verify that, after two plate presses, scrolling up and pressing the box Next lands on the third card. The clear test at line 3980 checks plate.locator(".plot .hits") inside the plate, where no plot tags exist, making is_hidden() a vacuous pass; it must check every page.locator(".plot .hits") tag is hidden.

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
