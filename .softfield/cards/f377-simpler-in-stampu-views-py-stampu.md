# Milestone F377: A review's Simpler: line plants on the board whose code it names

> **State:** done · **Area:** factory · **Origin:** review · **From:** M30 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f377-simpler-in-stampu-views-py-stampu-start`. Report: [`.softfield/reviews/f377-simpler-in-stampu-views-py-stampu.md`](../reviews/f377-simpler-in-stampu-views-py-stampu.md).
> Planted by the owner on 2026-12-09.

## Notes
Simpler: in `stampu/views.py`, `stampu/dreams.py` and `stampu/trips.py`, the four "refused while Claude is out" branches each copy the page context, error, words and `claude_out_context()` the same way; one `_out_refusal(ctx_page, words)` helper would save about 10 lines. From M30's review.

## What happened
The note is about Stampu's code (travel-companion), but it was planted on Softfield's board: Softfield's runner can't build it, since its tickets only reach Softfield's repo.

- M30's review (travel-companion) wrote the `Simpler:` line under "**Factory:**" in "6. What next", not under "**Product:**".
- The review page plants a quoted line by the bullet above it (`review_ideas` in `factory_dashboard/milestones.py`): under Factory, it goes to the factory's project, Softfield. The owner pressed "Plant and build" on it (request 2318, `from: m30/3`) and it landed here as F377.
- The project review's brief (`REVIEW` in `runner/prompts.py`) says where a `Simpler:` line goes ("under 6. What next") but not under which bullet. ADR 52 item 7 only spells out Softfield's own case (everything under Factory). F149's thread had already settled the rule: a project's own fixes go under Product, so they land on its board. M31 to M38's lines landed right; M30's slipped.

This card fixes the route, so a review's `Simpler:` line always plants on the board whose code it names. The Stampu refactor itself is travel-companion's work.

## Decisions
- **D1. A `Simpler:` line plants on the review's own project.** In `review_ideas`, a quoted line whose text starts with `Simpler:` takes the review's own project, whatever bullet it sits under: such a line only names files the milestone touched (the REVIEW brief), which are the project's own code. Its area is `product`, except on the factory's own project (where the review's project is the factory's), which keeps `factory`. Every other line keeps today's rule (the bullet above it). This builds on `review_ideas`' area rule and adds no setting or table.
- **D2. The project review's brief names the bullet.** `REVIEW`'s `Simpler:` sentence says the lines go under "6. What next"'s Product bullet, since they name the project's own code. `REVIEW_FACTORY` replaces that wording with the Factory bullet, as it already does for the suggestions.
- **D3. M30's line comes back with its Plant button.** With D1, M30's review shows its line `m30/3` as a travel-companion idea, which has no plant request there, so its plate offers Plant again. F377 (Softfield) keeps the plant it already made: nothing is moved or deleted by code.
- **D4. No mock-up.** The plate looks the same; only which board it plants on changes.

## Done when
- On M30's review page (travel-companion), the "Simpler: in `stampu/views.py`…" plate offers Plant, and planting it puts the card on travel-companion's board.
- A new project review writes its `Simpler:` lines under Product; Softfield's own reviews still write everything under Factory.
- All gates pass.
