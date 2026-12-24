# Milestone F417: Two clean-ups: one name for the part of the line, queue tests use their helper

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-23.

## Notes
- Simpler: in `runner/loop.py`, `work_queue` takes three switches for which part of the line to run (`take_tickets`, `lane_only`, `starred_only`); make them one argument that names the part, about 10 lines less. From F414's review.
- Simpler: in `factory_dashboard/thread.py`, `since_review` returns early with the "Nothing since the review" sentence that `_since_stands` already gives for no lines; drop the early return and let it fall through, about 7 lines less. From F405's review.
- Simpler: in `tests/factory_dashboard/test_queue.py`, make `test_done_and_dismissed_requests_never_show` and `test_cross_project_requests_show_their_own_project_names` send their requests with the file's own `_asked` helper instead of opening the database by hand, and drop the page and plan set-up neither uses; about 20 lines. From F411's review.
