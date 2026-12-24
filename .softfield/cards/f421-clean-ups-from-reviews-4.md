# Milestone F421: Clean-ups from reviews

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: `factory_dashboard/sheet.py`, `card.py` and `reports.py` each check by hand that a folder holds `runner/loop.py` and `factory_dashboard/app.py`, as `factorys_own` in `runner/planner_job.py` already does; call that one function and save about 12 lines. From F377's review.
- Simpler: in docs/how-it-works.md, replace the list of gates in step 5 with one sentence and a link to the list in docs/workflow.md, so the two can't disagree again; it saves about 13 lines. From F332's review.
