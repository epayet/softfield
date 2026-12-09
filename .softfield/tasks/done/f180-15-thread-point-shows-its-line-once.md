---
id: f180-15-thread-point-shows-its-line-once
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: [f180-14-memory-plate-buttons-reach-the-runner]
finding: f180-cp1-2
area: factory
files:
  - factory_dashboard/templates/thread.html
  - factory_dashboard/thread.py
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
On a card's thread, a `remember` point shows its suggestion once, as the memory plate in place of the point's action line.

### Context
Facts from the checkpoint on f180-07:
- `factory_dashboard/templates/thread.html` draws a point's `action` as `→ <line>` and then, for a `remember` point, the plate from `_remember_plate` in `factory_dashboard/thread.py`. The raw `> Remember (…): …` text shows twice. When the point has a plate, the plate replaces the action line; when the line doesn't parse (`_remember_plate` returns None), the action stays as today.
- `_remember_plate` calls `_factory_project(conn, "")`: pass the thread's own project name instead, so a factory that isn't registered falls back to it, not to an empty project.
- The test `test_a_remember_point_says_its_source_on_the_thread` passes on any page of `/planning/f6`, since the URL holds "f6". Assert the plate's own text, `from F6's thread`, inside the point.

### Done when
- a `remember` point on `/planning/f6` holds the plate with `from F6's thread`, and its `> Remember` text appears once in that point
- a `remember` point whose action is not a memory line shows its action as today, with no plate
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 3601
gate_failures: ['tests-fail-on-main', 'stopped']
tokens: 4492298
```
