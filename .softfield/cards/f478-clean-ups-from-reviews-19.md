# Milestone F478: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F459 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
- Simpler: `run_planner` and `run_setup` in `runner/planner_job.py` each report what a lead's reply couldn't use, keep its session and store its message with their own copy of the same lines, and F459 changed only one of them; make it one function both call, about 12 lines less. From F459's review.
- Simpler: `factory_dashboard/templates/proposal.html` writes the list "plan, mockup, replan" out six times; set it once at the top of the page from `NOTED_KINDS` in `runner/planner.py`, about 3 lines less and one place to change. From F450's review.
- Simpler: in `tests/factory_dashboard/test_planning.py`, about 30 places open and close the database by hand around one or two writes, which `_write` in the same file already does; use it where it fits, about 60 lines less. From F471's review.
