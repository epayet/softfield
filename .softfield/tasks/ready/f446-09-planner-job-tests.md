---
id: f446-09-planner-job-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 6000                      # a move counts its lines twice: removed and added
depends_on: [f446-08-replan-before-the-scheduler]
commands: [cp, sed -i]
files:
  - tests/runner/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_planner_job.py
---

### Goal
The tests of what a planner job, a project's setup job and the weekly report do move from `tests/runner/test_loop.py` to `tests/runner/test_planner_job.py`; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8) and its Replan. The code is `runner/planner_job.py`.
- Sections to move: "the planning room: the owner's messages go first", "one job answers every message waiting on its thread (F267 D2)", "a project started from the Projects page is set up by the lead", "the weekly report (F59 D5, D6)", with a planner reply's merges, its titles, its mock-ups and its plan branch.
- Staying (D3): which project's reply goes first, a starred reply, a setup that goes before every other job, Run this now, the pause.
- "a project whose main branch isn't called main (F121 D1)" sits between them: only its test about plans moves (`test_a_project_on_master_has_its_plans_drafted_from_it`).
- D4: `_config`, `_rows`, `fake_model` and the other helpers several files import. A fixture goes to `tests/runner/conftest.py`; `tests/runner/test_planner_job.py` may import the rest from `tests/runner/test_loop.py`, never the reverse.
- D7: the tickets and `.softfield/developer.md` that name a moved test.

### Done when
- each test named above is in `tests/runner/test_planner_job.py`, none renamed or edited beyond imports and patch targets
- `uv run pytest --collect-only -q tests/runner` counts the same number of tests before and after
- `tests/runner/test_planner_job.py` is at most 4,000 lines
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
