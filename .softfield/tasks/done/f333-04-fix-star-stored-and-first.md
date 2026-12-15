---
id: f333-04-fix-star-stored-and-first
milestone: f333-i-would-like-to-star-or
area: factory
difficulty: 5
depends_on: []
files:
- factory_dashboard/queue.py
tests:
- tests/runner/test_requests.py
- tests/runner/test_dispatch.py
- tests/runner/test_metrics.py
- tests/factory_dashboard/test_coming.py
finding: f333-i-would-like-to-star-or-P3855-2
---

### Goal
Fix a checkpoint finding on f333-01-star-stored-and-first-in-line: Queue stars are shared across projects instead of project-scoped

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f333-01-star-stored-and-first-in-line.md`. What it found is under Finding:
- f333-i-would-like-to-star-or-P3855-2, should-fix: in `factory_dashboard/queue.py`, line 309.

### Finding
f333-i-would-like-to-star-or-P3855-2: Queue stars are shared across projects instead of project-scoped
> `lit_plan` unions `starred_threads` for every project into one card-key set, while `build` marks any row whose card key appears in that set. A card starred in one project can therefore show `★` on the same short key in another project. Card D2 says ordering and starring remain within one project, and ticket f333-01 Goal requires the project's starred thread.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1345
gate_failures: []
tokens: 2791898
```
