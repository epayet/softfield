# Milestone F405: Simpler: in factory_dashboard/thread.py, thread_page's own…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-19.

## Notes
Simpler: in factory_dashboard/thread.py, thread_page's own query for the open star request repeats planning._open_star_requests; call that instead and drop about 7 lines. From F382's review.
