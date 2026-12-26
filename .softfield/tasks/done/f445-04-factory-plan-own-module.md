---
id: f445-04-factory-plan-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 4
max_diff: 6000                      # a move counts its lines twice: removed and added
depends_on: [f445-03-pick-own-module]
commands: [cp, sed -i]
files:
  - runner/loop.py
  - runner/factory_plan.py
  - runner/pick.py
  - runner/cli.py
  - runner/dispatch.py
  - .softfield/project.toml
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_factory_plan.py
  - tests/runner/test_cli.py
---

### Goal
The factory's plan (the one list the Queue page shows, the dry run prints and Run this now reads) lives in `runner/factory_plan.py`, with its tests in `tests/runner/test_factory_plan.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9), and follow f445-03's commit, which made `runner/pick.py`.
- To move from `runner/loop.py`: from `def dry_run_plan` to the end of `def print_plan`, less what f445-03 took: `def dry_run_factory`, `class _ProjectPlan`, `def factory_plan`, `def _ordered_with`, `def _sentence`, `def _past_the_mark`, `def _limit_words`, `def _claude_reading`, `def _runway`, `def store_plan`, `def _project_plan`, `def _card_of`, the `_stored_` readers, `def _parked_support`, `def _job_name`, with their constants (`NEXT`, `PRE_REVIEW_REASON`, `PRE_REVIEW_WAITS`, `_HEADS`).
- `PLAN_EVERY` stays: only `def run_projects` reads it. `PAUSED_WORDS` and `def _counted` are read by the plan and by the loop: D3, they go down with the plan and the loop imports them.
- `runner/factory_plan.py` never imports `runner/loop.py`: `def _named` in the loop reads `_project_plan` from it.
- D4: `store_plan` stays patched on `loop`, which from-imports it and calls it. `pre_review_pick` is patched on `loop` in three tests: patch it on the module that calls it for each.
- D6: the import of `runner.milestone` inside `_project_plan` moves with it: one for `runner/factory_plan.py`, one fewer for `runner/loop.py`.
- D5: the section "The factory's plan" of `tests/runner/test_loop.py` and the dry run's tests move when they call these functions; those that drive `project_round` or `run_projects` stay.
- D7: `runner/loop.py` lands at about 1,650 lines, so it leaves `over_limit`. Then D8; docstrings in `runner/dispatch.py` name ``loop.factory_plan``.

### Done when
- `runner/factory_plan.py` holds the plan and doesn't import `runner/loop.py`
- `runner/loop.py` is under 2,000 lines and off `over_limit`
- the tests that call the plan are in `tests/runner/test_factory_plan.py`, none renamed or edited beyond imports and patch targets
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` or `class` beside `runner/loop.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
