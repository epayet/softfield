---
id: f447-02-small-cycles
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
depends_on: [f447-01-replan-after-the-splits]
commands: [sed -i]
files:
  - runner/agents.py
  - runner/config.py
  - runner/local_model.py
  - runner/gitops.py
  - runner/gates.py
  - runner/tasks.py
  - runner/look.py
  - runner/session.py
  - runner/review_job.py
  - runner/developer_job.py
  - runner/bench.py
  - runner/pick.py
  - runner/router.py
  - runner/waits.py
  - factory_dashboard/app.py
  - factory_dashboard/coming.py
  - factory_dashboard/projects.py
  - .softfield/project.toml
tests:
  - tests/runner/test_local_model.py
  - tests/runner/test_agents.py
  - tests/runner/test_config.py
  - tests/runner/test_gates.py
  - tests/runner/test_tasks.py
  - tests/runner/test_look.py
---

### Goal
Fifteen imports inside functions that need only a small function moved down, or nothing at all, sit at the top of their files; nothing the runner or the dashboard does changes.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D1–D8).
- `def is_local`, with `LOCAL_PROVIDER`, goes from `runner/local_model.py` to `runner/agents.py`: `def _local_model` in `runner/config.py` and `def co_author` in `runner/gitops.py` import it at the top. Its other callers (`runner/bench.py`, `developer_job.py`, `local_model.py`, `pick.py`, `router.py`, `session.py`, `waits.py`) import it from there.
- `runner/config.py` then imports only `runner/metrics.py` and `runner/agents.py`: `runner/gitops.py` and `runner/tasks.py` import `project_main` and `project_checks` at the top.
- `def matches_any`, `def is_test_file` and `def is_test_code`, with `TESTS_DIR`, go from `runner/gates.py` to `runner/config.py`, beside `class Checks` which they read: `def preflight` in `runner/tasks.py` imports them at the top.
- `STAND_IN` goes from `runner/review_job.py` to `runner/session.py`, beside the other roles and kinds: `def _copilot_direction` in `runner/developer_job.py` uses it from there.
- To the top as they are, hiding no cycle: the three imports of `connect` in `runner/look.py` (the one of the app stays inside its function, on purpose), two of `runner.metrics` in `factory_dashboard/app.py`, `runner.dispatch` in `factory_dashboard/coming.py`, `runner.dispatch` and `_slug` in `factory_dashboard/projects.py`.
- D7: the counts. `runner/config.py`, `runner/gitops.py`, `runner/tasks.py` and `factory_dashboard/coming.py` leave the table; `runner/look.py` goes to 1. Then D8.

### Done when
- none of the imports above is inside a function, and the table's total is 15 lower
- `runner/agents.py` imports no module of ours when it runs, and `runner/config.py` only `runner/metrics.py` and `runner/agents.py`
- the tests of the moved functions are in the test files of their new modules, none edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
