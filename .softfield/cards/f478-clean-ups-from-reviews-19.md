# Milestone F478: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F459 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
- Simpler: `run_planner` and `run_setup` in `runner/planner_job.py` each report what a lead's reply couldn't use, keep its session and store its message with their own copy of the same lines, and F459 changed only one of them; make it one function both call, about 12 lines less. From F459's review.
