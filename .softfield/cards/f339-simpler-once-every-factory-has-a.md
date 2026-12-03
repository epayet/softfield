# Milestone F339: The dashboard shows the runner's stored plan and orders no ticket itself

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-02.

## Notes
Simpler: once every factory has a stored plan, drop the pre-plan branch of `factory_dashboard/templates/_partials/queue.html` and the queue, queued_jobs, lane and next context `factory_dashboard/overview.py` builds for it, so the dashboard never orders tickets itself (about 80 lines). From F279's review.
