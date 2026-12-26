# Milestone F341: Idea plate: draw the lead's line under your words once, not in two branches

> **State:** done · **Area:** factory · **Origin:** review · **From:** F326 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-05. Base: git tag `f341-simpler-factory-dashboard-templates-partials-idea-2-start`. Report: [`.softfield/reviews/f341-simpler-factory-dashboard-templates-partials-idea-2.md`](../reviews/f341-simpler-factory-dashboard-templates-partials-idea-2.md).
> Planted by the owner on 2026-12-02.

## Notes
Simpler: factory_dashboard/templates/_partials/idea.html draws the lead's line under "your words" the same way in its on-its-way and planted branches; move that `{% if idea.sent %}` block above the branch for both, saving about 3 lines. From F326's review.

## Decisions
- **D1. One shared line, just before the chain.** The on-its-way and planted branches each open with the same `{% if idea.sent %}<span class="lead-words">{{ lead_line }}</span>{% endif %}`. Replace both with one block right before `{% if plantable %}`, guarded `{% if idea.sent and not plantable %}`. It can't go above the chain unguarded: the plantable branch draws its own lead line, with `data-editing` and the "Put them back" button, after the box, and that one stays where it is. With the guard, the line still lands right after the quote and before "On its way" or the planted link, so the page reads the same (6 lines become 3).
- **D2. Nothing on screen changes,** so no mock-up and no new test: F327's `test_a_plate_planted_with_changed_words_shows_them_and_the_leads` in `tests/factory_dashboard/test_thread.py` already covers planted, on its way and refused plates sent with the owner's words, and must pass unchanged.
- **Builds on** `_partials/idea.html` only; adds no mechanism and makes nothing removable.

## Tickets
- f341-01-one-lead-line-for-sent-plates (developer)
