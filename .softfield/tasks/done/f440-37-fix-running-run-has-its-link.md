---
id: f440-37-fix-running-run-has-its-link
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
depends_on: []
files:
- factory_dashboard/templates/project.html
tests:
- tests/factory_dashboard/test_projects.py
finding: f440-let-s-find-opportunities-to-reduce-running-link
---

### Goal
A run that is still going can be opened from its project's page, like any other run.

### Context
Since f440-09, the Runs table in `factory_dashboard/templates/project.html` links only a run that has ended: a running one is the bare word "running", with no way to open it. Before, every run was linked, and f440-09 asked for "each run reads by its end, or "running" when it has none, and links to the run with the project in the address".

In `tests/factory_dashboard/test_projects.py`, `test_runs_shows_running_when_no_end_time` asserts zero run links, which pins the fault: it must assert the one link, its `href` (`/runs/20261001-120000?project=noruns`) and its text `running`.

### Done when
- a run with no end has a link reading "running" to the run, with the project in the address
- an ended run still reads by its short end time and links as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 650
gate_failures: []
tokens: 300749
```
