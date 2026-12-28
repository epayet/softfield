# Milestone F465: A review runs the tests in parallel, as every other check does

> **State:** done · **Origin:** review · **From:** F453 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-28. Base: git tag `f465-let-a-review-run-the-tests-start`. Report: [`.softfield/reviews/f465-let-a-review-run-the-tests.md`](../reviews/f465-let-a-review-run-the-tests.md).
> Planted by the owner on 2026-12-27.

## Notes
Let a review run the tests in parallel: its brief gives a plain `uv run pytest`, which wasn't done after 10 minutes on F453, while the same tests with `-n 6` took 2 min 12 s (`check_line` in `runner/prompts.py`). -- I thought we had parallels tests already? Otherwise yes of course. Are tests slow again?

## Outcome
A review runs the whole test suite in about 2 minutes, in one command, instead of hitting its 10-minute limit.

## Done when
- On Softfield, the test command in a review's brief runs on the project's 16 workers, as `softfield check-all` and the gates do.
- A project with no workers set gets the same command as today.
- `bug-06-review-suite-fits-one-call`, which asks for the same change, has left the queue.

## What happens today (2026-12-27, checked against main)
- Tests run in parallel since F71 (`test_workers = 16` in `.softfield/project.toml`), but only where the runner types the command: `check-all` (`runner/checks.py`) and the test gates (`runner/gates.py`) add `-n 16` through `worker_args` and `suite_args` in `runner/config.py`.
- `check_line` in `runner/prompts.py` writes the command for a job's brief and leaves the workers out. Two briefs use it: the review's (`runner/milestone.py`, the whole suite) and the escalation's (`runner/lead_job.py`, the ticket's tests).
- **The suite isn't slow again.** The slowest passing `all-tests` gate of the day, from the `jobs` table: 312 s on 6 November, 89 s on 1 December, 117 s on 27 December. In one process it took 19.6 minutes before F71, and passes 10 minutes today.
- Reviews have reported this since F144; F175, F296, F324, F330, F331, F425 and F453 did too. bug-06 has been ready since F231's plan (2026-11-17) and is #30 in line.

## Decisions
- **D1. `check_line` adds `worker_args(checks)`** between the project's `test` command and the tests, in the order the gates use. It builds on that function; no new setting. Both briefs get it: the `task-tests` gate already runs a ticket's own tests on workers.
- **D2. This card replaces bug-06**, whose text quotes an older prompt: f465-01 removes its file from `.softfield/tasks/ready/`.

## Tickets
| # | id | who | depends on | what |
|---|----|-----|------------|------|
| 01 | review-tests-on-workers | lead | – | D1, D2 |
