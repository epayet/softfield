---
id: f400-01-pausing-keeps-the-job-plate
milestone: f400-pausingthe-runner-on-desktop-stops-showing
difficulty: 2
depends_on: []
files:
  - factory_dashboard/app.py
tests:
  - tests/factory_dashboard/test_app.py
area: factory
---

## Goal
While a pause is asked and a ticket's job still runs, the top bar keeps the job's time and attempt (its "Job" plate), as it does while the job runs unpaused.

## Context
- `factory_dashboard/app.py`: `factory_status`. The `asked == "pause"` branch returns `Status(pausing, "warn asked", "resume", dot=dot)` without `job_for` or `attempt`; the `if job:` branch below computes both (`machine.on_for_delta`, `overview.attempt_words`). Work them out once for the live job, before the asked branch, and pass them to both returns.
- `factory_dashboard/templates/_partials/bar_status.html` draws the plate whenever `job_for` is set: no template change.
- Card: `.softfield/cards/f400-pausingthe-runner-on-desktop-stops-showing.md`, D1.
- Tests to follow: `test_the_top_bar_says_how_long_the_job_has_run_and_which_attempt` in `tests/factory_dashboard/test_app.py`, and the `_pause_asked` setup in the same file.

## Done when
- With a pause asked and a developer ticket's job live, the status's words are still "Pausing after …", and its `job_for` and `attempt` are the same as without the pause ("attempt N of M"); the bar's HTML has the `.job` plate.
- With a pause asked and no live job (between jobs, waiting for Claude), `job_for` and `attempt` stay None.
- Once the pause has taken ("Paused by you since …") with no planner or setup job, there is no plate, as today.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1384
gate_failures: []
tokens: 1747173
```
