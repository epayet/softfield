---
id: f317-03-fix-test-app-uses-open
milestone: f317-simpler-tests-factory-dashboard-test-app
area: factory
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_app.py
tests:
- tests/factory_dashboard/test_app.py
- tests/factory_dashboard/test_agents.py
finding: f317-simpler-tests-factory-dashboard-test-app-P3051-1
---

### Goal
Fix a checkpoint finding on f317-02-test-app-uses-open-page: Simple route functions remain instead of using open_page

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f317-02-test-app-uses-open-page.md`. What it found is under Finding:
- f317-simpler-tests-factory-dashboard-test-app-P3051-1, blocking: in `tests/factory_dashboard/test_app.py`, line 2060.

### Finding
f317-simpler-tests-factory-dashboard-test-app-P3051-1: Simple route functions remain instead of using open_page
> f317-02 Goal: test_app.py and test_agents.py open pages with conftest.open_page instead of duplicated routes. Done when: test_app.py and test_agents.py hold no route function that only serves static files and client.get. test_app.py still contains many such route definitions (for example lines 2060, 2098, 2119, 2143, 3953, 3973, 4014, 4042, 4119, 4155, 4214, 4248, 4290, 4311, 4347, 4384, 4590, 4622, 4652, 4682, 5219, 5250, 5288, 5322, 5429, 5473), plus the simple _open_tickets helper at line 3363.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: escalated
reason: pre-flight failed
attempts: 0
tokens: 0
logs: .softfield/var/runs/20261201-133850/f317-03-fix-test-app-uses-open
```
