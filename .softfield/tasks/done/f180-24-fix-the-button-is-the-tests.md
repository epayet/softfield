---
id: f180-24-fix-the-button-is-the-tests
milestone: f180-how-does-one-mould-their-taste
agent: lead
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_milestones.py
tests:
- tests/factory_dashboard/test_milestones.py
- tests/factory_dashboard/test_memory.py
finding: f180-how-does-one-mould-their-taste-C3768-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f180-23-fix-the-button-is-the-tests's tests: Memory button tests do not check every exact label and refusal

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f180-23-fix-the-button-is-the-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f180-how-does-one-mould-their-taste-C3768-1, should-fix: in `tests/factory_dashboard/test_milestones.py`, line 3626.

### Finding
f180-how-does-one-mould-their-taste-C3768-1: Memory button tests do not check every exact label and refusal
> The test suite does not verify exact main-button labels for `Forget` and `Change`, exact `Remember again`/`Forget again`/`Change again` refusals, or absence of button text `Keep` consistently. The weak checks allow renamed or remaining labels to pass.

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
