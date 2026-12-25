# Milestone F432: Clean-ups from reviews: checkpoint shadow, Ask the lead box, Plant box tests

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: remove the checkpoint's shadow from `runner/review_job.py` (`shadow_checkpoint`, `_shadow`) and its tests: it ran once, on 2 October, and the bench replaced it (ADR 16 item 10); about 50 lines of code less, plus its tests. From F345's review.
- Simpler: in factory_dashboard/static/idea.js, memoryAskSend builds the quoted line again as memoryAsk does and closes the box again as memoryAskCancel does; share one function for each, about 15 lines less. From F380's review.
- Simpler: in tests/factory_dashboard/test_planning.py, merge the four tests of the Plant box as it opens (the send button's words, its class, its line and the lane switch off) into one that reads the page once, about 25 lines less. From F197's review.
