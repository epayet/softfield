---
id: f296-08-fix-code-plate-on-harvested-tests
milestone: f296-show-each-milestone-s-net-code
difficulty: 1
depends_on: []
files:
- tests/factory_dashboard/test_board.py
tests:
- tests/factory_dashboard/test_board.py
finding: f37-in-planning-mode-it-tends-to-C4716-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f296-05-code-plate-on-harvested-only's tests: Stage absence tests are not scoped to the target card

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f296-05-code-plate-on-harvested-only.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f37-in-planning-mode-it-tends-to-C4716-2, should-fix: in `tests/factory_dashboard/test_board.py`, line 1020.

### Finding
f37-in-planning-mode-it-tends-to-C4716-2: Stage absence tests are not scoped to the target card
> The ripe and planted tests use `class="card-code" not in board_client.get("/board").text`, so a plate on the target ripe/planted card can be masked if the page has no other plate, and the target card is not actually checked. The tests must inspect the specific card slot and confirm it has no plate.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 486
gate_failures: []
tokens: 238704
```
