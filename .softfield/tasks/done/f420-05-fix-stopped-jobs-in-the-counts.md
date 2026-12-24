---
id: f420-05-fix-stopped-jobs-in-the-counts
milestone: f420-now-that-that-we-can-safely
difficulty: 3
depends_on: []
agent: lead
area: factory
files:
  - factory_dashboard/queries.py
  - factory_dashboard/reports.py
  - factory_dashboard/agents.py
tests:
  - tests/factory_dashboard/test_queries.py
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_agents.py
finding: f420-now-that-that-we-can-safely-F1
---

### Goal
A job that stopped short (skipped or paused by the owner, refused, parked, interrupted) is not counted as a developer's attempt on the milestone, Reports and Agents pages.

### Context
- Read D6 in `.softfield/cards/f420-now-that-that-we-can-safely.md`. `STOPPED_SHORT` in `runner/metrics.py` lists the notes; `factory_dashboard/queries.py` already imports it and compares a job's `note` with it, whole: "paused by you; its gates ran again" is an attempt.
- A stopped job's row is `outcome="failed"`, `note="paused by you"`, and the job that goes on is a second row on the same ticket with the same `attempt` number.
- Three places count every job of `LOCAL_ROLES` as an attempt: `def _results_of` in `factory_dashboard/queries.py`; `def _numbers` and `def _last_attempts` in `factory_dashboard/reports.py`; `def _efficiency` in `factory_dashboard/agents.py`.
- Write the rule once, a small function in `factory_dashboard/queries.py` that takes a job's row and says whether it is a developer's attempt, and call it from all of them.
- In `_last_attempts`, the job "just before" a last attempt tells whether it was directed: a stopped last attempt between the direction and the one that goes on must not hide the direction.
- Dollars, tokens, hours, minutes and the number of jobs still count every job: that work was done and paid for.
- Test to follow: `test_a_job_the_owner_stopped_is_no_failed_attempt_anywhere` in `tests/factory_dashboard/test_queries.py`.

### Done when
- a merged ticket whose first job is noted "paused by you" and whose second passed: `milestone_results` gives `attempts` 1, `first_attempt` 1 and `pass_rate` 1.0
- the same ticket in `week`: `attempts` 1 and `passed` 1 for its agent, and `hours` adds up both jobs
- the same ticket in the Agents page's efficiency row: first-attempt pass 100, attempts per merge 1.0, and minutes per merge adds up both jobs
- a Copilot direction, then a local last attempt noted "paused by you", then one that passed: one row "Qwen after Copilot's direction" with 1 attempt and 1 passed, and no "Qwen alone" row
- a ticket whose only job was stopped is in none of the attempt counts, and the milestone's results don't count it as a developer's ticket tried
- a job noted "paused by you; its gates ran again", and one still running, count as they do today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
