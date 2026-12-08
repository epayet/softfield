---
id: f368-05-fix-planted-to-build-in-tests
milestone: f368-show-planted-to-build-on-the
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_milestones.py
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_milestones.py
- tests/factory_dashboard/test_thread.py
finding: f368-show-planted-to-build-on-the-P3514-4, f368-show-planted-to-build-on-the-P3514-5
tests_only: true
---

### Goal
Fix 2 checkpoint findings on f368-02-planted-to-build-in-the-list-and-thread's tests: Milestones-row test checks the whole row instead of Title-cell content; Thread test misses stamp/tag behavior with and without the build plate

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f368-02-planted-to-build-in-the-list-and-thread.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f368-show-planted-to-build-on-the-P3514-4, should-fix: in `tests/factory_dashboard/test_milestones.py`, line 3389.
- f368-show-planted-to-build-on-the-P3514-5, should-fix: in `tests/factory_dashboard/test_thread.py`, line 2582.

### Finding
f368-show-planted-to-build-on-the-P3514-4: Milestones-row test checks the whole row instead of Title-cell content
> It does not parse the Title cell or prove the card-built tag is the first content before the title. It therefore permits the tag appearing elsewhere or not starting the title.

f368-show-planted-to-build-on-the-P3514-5: Thread test misses stamp/tag behavior with and without the build plate
> The test only covers a tag with no plate and no card_meta? It does not prove the tag remains beside the stamp while the 'Planted to build' plate is present, remains when the plate is absent, or is absent for an unbuilt thread.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 2762
gate_failures: ['stopped']
tokens: 2162014
```
