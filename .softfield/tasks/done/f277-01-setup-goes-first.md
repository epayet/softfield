---
id: f277-01-setup-goes-first
milestone: f277-why-did-the-runner-decide-to
agent: lead
difficulty: 4
depends_on: []
files:
  - runner/loop.py
  - runner/dispatch.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_dispatch.py
---

### Goal
In `softfield run`, a project being set up gets its setup before any other project's work, wherever it stands in the projects' order, and also when it was started in the middle of another project's turn.

### Context
Read D1 to D4 and "The blocked run" in `.softfield/cards/f277-why-did-the-runner-decide-to.md`, then `project_round`, `run_projects`, `work_queue` (the `being_set_up` lines), `apply_owner_requests` and `factory_plan` in `runner/loop.py`, `setting_up` in `runner/planner_job.py`, and `group` and `WHY_HERE` in `runner/dispatch.py`. `runner/**` is protected: tests first.
- Follow the two-project tests in `tests/runner/test_loop.py` (`_jobs_run`, `_second_project`, `_real_turn`, `_star`) and its `_started_from_the_page` for a project being set up.
- ADR 54 holds: while the owner's pause is on, no setup starts. Don't change that.
- Today `project_round` already runs the setup when its project is first in the order and the other reply isn't starred. The cases that fail today are the ones in Done when.
- Trap for D2: a `work_queue` turn that only returns False doesn't end the round, since `project_round` goes on to its next pass and would run the queued reply there. The round itself has to stop, and the next one has to start without the idle wait.
- `setting_up` reads the metrics database; some `project_round` tests pass stand-in sessions that have none.

### Done when
- with a setup queued in the project that is second in the order, the round runs it before the first project's planner reply, its starred reply, its fast-lane ticket and its ordinary ticket
- the row the owner pressed Run this now on still goes before a setup
- while the owner's pause holds, the round starts no setup; after the resume the setup goes first
- a setup that can't go yet (parked until Claude's reset) doesn't hold the round: the other projects' work goes on
- when a turn of `softfield run` applies a `new_project` request that worked, that round starts no job, and the next round follows at once, reads the projects again and runs the new project's setup first, before a reply queued in the same batch
- a `new_project` request that was refused ends no round, and the single-project `runner run` goes on as today
- the stored plan and `softfield run --dry-run` list the setup first, in the fast lane's group, and its reason says that a new project's setup goes before everything else, without the words "fast lane"; `picked` names it
- with no project being set up, the order and the plan are as today
- the docstrings of `project_round` and `factory_plan` and the head of `runner/dispatch.py` say the new order
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
