# Milestone F326: Idea plate: test "still plantable" once, not twice

> **State:** done · **Area:** factory · **Origin:** review · **From:** F302 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-02. Base: git tag `f326-simpler-factory-dashboard-templates-partials-idea-start`. Report: [`.softfield/reviews/f326-simpler-factory-dashboard-templates-partials-idea.md`](../reviews/f326-simpler-factory-dashboard-templates-partials-idea.md).
> Planted by the owner on 2026-12-01.

## Notes
Simpler: factory_dashboard/templates/_partials/idea.html repeats its "still plantable" condition as `plantable` and as the if/elif/else below it; draw the tag's "your words" from inside one branch and drop the extra set (about 2 lines, and one condition to keep in step). From F302's review...

## Decisions
- **D1. One condition, read in both places.** Keep `{% set plantable = … %}` and make the branches use it: `{% if plantable %}` (the box, the buttons, Edit first) `{% elif idea.state == "on its way" %}` (the on-its-way line) `{% else %}` (the planted link). The "still plantable" test then lives on one line only. The tag's "your words" stays inside `.tag`, where F302 put it; moving it into a branch would take it out of the tag line and change the plate's look.
- **D2. Nothing on screen changes,** so no mock-up and no new test: the F302 and F164 tests in `tests/factory_dashboard/test_thread.py` already cover every state (planted, on its way, refused, plantable) and must pass unchanged. With no test file changed, the tests-fail-on-main gate has nothing to check.
- **Builds on** `_partials/idea.html` only; adds no mechanism and makes nothing removable.

## Tickets
- f326-01-one-plantable-condition (developer)
