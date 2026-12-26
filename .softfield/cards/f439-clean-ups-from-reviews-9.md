# Milestone F439: Clean-ups from reviews: Sign off button, the lead's messages, Agents filter

> **State:** idea · **Area:** factory · **Origin:** review · **From:** F65 · **Edited:** no
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: factory_dashboard/templates/thread.html and factory_dashboard/templates/milestone.html each draw the Sign off button, its "Signing off" shape and its status; share one partial, about 8 lines less. From F65's review.
- Simpler: in runner/planner_job.py, `_setup_said` and `run_planner` each look up the runner's message or the owner's request with the same lines; make both use one function, about 12 lines less. From F267's review.
- Simpler: in `factory_dashboard/agents.py`, `efficiency`, `agents_roles`, `by_kind_data` and `rating_data` each build the same project and milestone filter by hand; build it in one helper, about 15 lines less. From F179's review.
