---
id: f446-15-room-in-the-loop-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 3
depends_on: [f446-14-remove-two-scratch-files]
finding: f446-split-the-six-test-files-over-F2
files:
  - .softfield/cards/f446-split-the-six-test-files-over.md
  - tests/runner/test_loop.py
  - tests/runner/test_gates.py
  - tests/runner/test_runs.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_lead_job.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_gates.py
  - tests/runner/test_runs.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_lead_job.py
---

### Goal
`tests/runner/test_loop.py` has room for the tickets that add tests to it: the tests in it that are about another module move to that module's file; no test changes.

### Context
Read D2, D3, D4 and D7 in `.softfield/cards/f446-split-the-six-test-files-over.md`. The file is 3,935 lines and the `size` check stops a ticket at 4,000 with no retry, while about 20 waiting tickets name it. These tests are left over from the moves:
- To `tests/runner/test_gates.py` (the code is `def run_e2e` in `runner/gates.py`): `test_end_to_end_tests_run_only_where_the_project_names_them` and `test_end_to_end_tests_run_the_projects_command_and_name_it`.
- From the section "a project whose main branch isn't called main (F121 D1)", each to the file of the job it runs: `test_a_project_on_master_has_its_tickets_developed_on_it` to `tests/runner/test_developer_job.py`; `test_a_lead_ticket_and_an_escalation_land_on_master` and `test_a_job_interrupted_on_master_is_put_away_off_it` to `tests/runner/test_lead_job.py`; `test_a_session_opens_only_on_the_projects_main_branch` and `test_a_repo_on_master_whose_project_doesnt_say_so_is_refused` to `tests/runner/test_runs.py`, as `def open_session` in `runner/runs.py` refuses. `_back_on_master` goes with the lead's tests, and the developer's imports it from there, as it does `GUIDE` today.
- A helper only the moved tests use moves with them; one the staying tests use stays and is imported (D4). `on_master` is already in `tests/runner/conftest.py`.
- The pushes, the pictures and the rounds stay: their code is in `runner/loop.py`.

### Done when
- the seven tests are in the files named above, none renamed or edited beyond imports and patch targets, and `tests/runner` collects as many tests as before
- `tests/runner/test_loop.py` is under 3,800 lines, and its line in the card doc's "As built" table and the note below it say what it is now
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
