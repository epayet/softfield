---
id: f279-17-overview-next-in-line-keeps-its-rows
milestone: f279-i-would-like-to-be-able
difficulty: 2
depends_on: []
files:
  - factory_dashboard/queue.py
  - factory_dashboard/templates/_partials/queue.html
tests:
  - tests/factory_dashboard/test_overview.py
finding: f279-i-would-like-to-be-able-F3
---

### Goal
The Overview's Next in line shows the plan's first six rows that are not waiting, as it did before f279-15, jobs and the fast lane included.

### Context
Read `factory_dashboard/queue.py` (`Queue`, `build`) and the `{% if plan %}` branch of `factory_dashboard/templates/_partials/queue.html`; `git show e664cabdd` shows the change.
- f279-15 removed `Queue.belt` (the first 6 rows whose group is not `waits`, in the plan's order) and made the Overview loop over `plan.go`. `go` holds only the group `go`: the `lane` and `jobs` rows no longer show on the Overview, and the list is not capped (the whole go group, however long).
- f279-04's Context says the panel shows "its first rows (the jobs, then three tickets)", and its Done when says the Overview's rows and `/queue`'s first rows agree in order.
- No test in `tests/factory_dashboard/test_overview.py` stores a plan with a `jobs` or `lane` row and more than six rows not waiting, so the change passed.

### Done when
- with a stored plan holding a job row, a fast-lane ticket and a go ticket, the Overview's Next in line lists all three, in the plan's order, each with its number
- with a stored plan of eight rows that are not waiting, Next in line lists the first six and "The whole queue ›" is still there
- a `waits` row is not in Next in line
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1665
gate_failures: []
tokens: 2690283
```
