---
id: f180-23-fix-the-button-is-the-tests
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_milestones.py
tests:
- tests/factory_dashboard/test_milestones.py
- tests/factory_dashboard/test_memory.py
finding: f180-how-does-one-mould-their-taste-C3763-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f180-18-the-button-is-the-verb's tests: The memory plate test can pass while a Keep button remains

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f180-18-the-button-is-the-verb.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f180-how-does-one-mould-their-taste-C3763-2, should-fix: in `tests/factory_dashboard/test_milestones.py`, line 3626.

### Finding
f180-how-does-one-mould-their-taste-C3763-2: The memory plate test can pass while a Keep button remains
> `assert "Keep" in html` checks the prose line, not the main button, so a page containing "Keep a replan ticket" passes even if the button still says Keep. The test must check exact `Remember</button>`, `Forget</button>`, and `Change</button>` labels, exact `Remember again`/`Forget again`/`Change again` refusals, and no `Keep` button text.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 454
gate_failures: []
tokens: 449306
```
