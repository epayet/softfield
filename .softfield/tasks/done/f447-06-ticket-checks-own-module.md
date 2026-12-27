---
id: f447-06-ticket-checks-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-05-requests-below-the-scheduler]
commands: [cp, sed -i]
files:
  - runner/developer_job.py
  - runner/ticket_checks.py
  - runner/lead_job.py
  - runner/review_job.py
  - runner/loop.py
  - runner/owner.py
  - runner/requests.py
  - runner/approvals.py
  - runner/factory_plan.py
  - runner/bench.py
  - factory_dashboard/overview.py
  - .softfield/project.toml
tests:
  - tests/runner/test_developer_job.py
  - tests/runner/test_ticket_checks.py
  - tests/runner/test_lead_job.py
  - tests/runner/test_loop.py
  - tests/runner/test_owner.py
  - tests/factory_dashboard/test_overview.py
---

### Goal
What a lead ticket's job and a developer's share (the checks run and judged, main found red, a ticket blocked) lives in `runner/ticket_checks.py`, below both, with its tests in `tests/runner/test_ticket_checks.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D1–D8), and follow f447-05's commit.
- `def run_task` in `runner/developer_job.py` calls `def run_lead_task` in `runner/lead_job.py`, which imports ten names from the developer's module. Those go down, so `runner/developer_job.py` can import `runner/lead_job.py` at the top.
- To move from `runner/developer_job.py`: `STRUCTURE_NEEDS` and `def _block_structure`, `def _logs_dir`, `def merge_ticket` (the lead's job calls it), `def waiting_behind` (`block` calls it, D4), and from `def _merged_line` to the end of the file: `def _check_results`, `def _check_all`, `def _on_main`, `def red_main_text`, `def _mender`, `def _mender_in`, `def _is_mender`, `def look_for_mender`, `def _main_is_red`, `def _waits_for_red_main`, `def _look_at_main`, `def waits_for_main`, `def _held_by_red_main`, `def blocked_text`, `def block`, `def _look_at_block`, `def _run_of`, `def _queue_look`, `def _resolve_items`, `def _resolve_item`, with their constants (`MAIN_RED_KIND` and `BLOCKED_KIND` among them).
- What stays: the attempts, the direction, the prompt, `def _merge`, `def _finish_escalation`. If one of the functions above calls one that stays, it stays too unless `runner/lead_job.py` needs it.
- Grep `runner/` and `factory_dashboard/` for `developer_job.` and the from-imports of each moved name: `MAIN_RED_KIND`, `BLOCKED_KIND`, `blocked_text`, `_held_by_red_main` and `block` have callers outside the two jobs (`runner/loop.py`, `approvals.py`, `owner.py`, `factory_plan.py`, `review_job.py`, `factory_dashboard/overview.py`). The tests of `test_loop.py`, `test_owner.py` and `test_overview.py` that only call one to check their own result stay and change their imports.
- D7: `runner/developer_job.py` leaves the table. Then D8.

### Done when
- `runner/lead_job.py` doesn't import `runner/developer_job.py`, and `runner/ticket_checks.py` imports neither
- the only imports inside functions left in `runner/` are the two kept on purpose, in `runner/cli.py` and `runner/look.py`, and the one of the dashboard's field in `runner/planner_job.py`
- the tests about the moved functions are in `tests/runner/test_ticket_checks.py`, none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
