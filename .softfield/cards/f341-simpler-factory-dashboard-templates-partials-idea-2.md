# Milestone F341: Idea plate: draw the lead's line under your words once, not in two branches

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-02.

## Notes
Simpler: factory_dashboard/templates/_partials/idea.html draws the lead's line under "your words" the same way in its on-its-way and planted branches; move that `{% if idea.sent %}` block above the branch for both, saving about 3 lines. From F326's review.
