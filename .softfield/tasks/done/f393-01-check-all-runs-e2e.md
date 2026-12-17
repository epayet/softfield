---
id: f393-01-check-all-runs-e2e
milestone: f393-run-a-project-s-end-to
difficulty: 3
depends_on:
  - f373-01-e2e-command-from-project
files:
  - runner/checks.py
  - runner/loop.py
  - runner/milestone.py
  - runner/gates.py
  - docs/workflow.md
tests:
  - tests/runner/test_checks.py
agent: lead
area: factory
---

## Goal
`check-all` runs the project's end-to-end tests as its last check, `e2e`, so a developer pass, an escalation's finish or a lead ticket that breaks one fails on its own branch instead of stopping the milestone's review (ADR 63).

## Context
- `.softfield/adr/63-check-all-runs-the-end-to-end-tests.md`, items 1–5.
- `.softfield/cards/f393-run-a-project-s-end-to.md`, Decisions D1 to D4.
- `runner/checks.py`: `check_all`, its `runs` list and the `only` filter the red-main look uses.
- `runner/loop.py`: `run_e2e` and `NO_E2E`, which f373-01 changed to run `[checks] e2e_command`.
- `runner/milestone.py`: `_e2e` and `review_milestone`, the review's run, which stays.
- `runner/lead_job.py`: `_settle_lead_task` and `_main_is_red`, which hold a lead ticket when main fails the same checks (F106 D5); nothing to change there, but a test should show `e2e` takes that path like `tests`.
- `runner/gates.py`: `is_test_file`'s docstring.
- `docs/workflow.md`: "Per-task loop" step 5 (the gate list) and "Milestone review loop" (its Trigger line).

## Done when
- `check_all` ends with a check named `e2e` that runs the same function the review runs; with `[checks] e2e` empty it passes and runs nothing; with folders named, a failing run fails the check with the run's output; `only=["e2e"]` runs it alone.
- `runner/checks.py` and `runner/milestone.py` call one function for the end-to-end run; no import cycle; the existing tests that patch `milestone.run_e2e` still pass.
- `docs/workflow.md`'s gate list names the `e2e` check (only where the project names end-to-end folders, ADR 63), and its review Trigger says they already ran at every merge and run again before round 1.
- `is_test_file`'s docstring no longer says end-to-end tests run only on staging.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
