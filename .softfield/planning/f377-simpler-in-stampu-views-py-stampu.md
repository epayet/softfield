# F377: A review's Simpler: line plants on the board whose code it names

The planning thread behind F377's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-09 08:08

> Simpler: in `stampu/views.py`, `stampu/dreams.py` and `stampu/trips.py`, the four "refused while Claude is out" branches each copy the page context, error, words and `claude_out_context()` the same way; one `_out_refusal(ctx_page, words)` helper would save about 10 lines. From M30's review.

## The lead, 2026-12-09 09:29

> I looked into this card instead of planning the refactor. The `stampu/` files are in Stampu's own project (travel-companion), not Softfield, so Softfield's runner can't build this change. I've drafted a two-ticket fix so it doesn't happen again. Both drafts pass `softfield check-tickets`; the only problems it reported are in other cards' drafts.
>
> 1. **This note is Stampu's work, but it was planted on Softfield's board**: The `_out_refusal` refactor is in Stampu's code (travel-companion). Softfield's tickets can only change Softfield's own files, so this card can't build it. M30's review (on travel-companion) put the line under "Factory" in What next instead of "Product". The review page sends Factory lines to the factory's project, so your "Plant and build" (request 2318, from m30/3) landed it here as F377. The other Simpler lines, M31 to M38, all landed on Stampu correctly. M30's was the only one that slipped.
>    Action: F377 becomes the fix for this route (points 2 and 3). The Stampu refactor goes back to Stampu (point 4).
> 2. **A Simpler: line always plants on the review's own project**: A Simpler: line only names files the milestone changed, which are always that project's own code. So the review page will send it to the review's own project, whatever heading it sits under. This also catches M30's line, which is already written, and any future slip by a model. On Softfield's own reviews nothing changes. A Simpler line is a one-line fix; a small developer ticket that follows the existing area tests.
>    Action: Ticket f377-01 (developer).
> 3. **The review's instructions say which heading Simpler: lines go under**: The project review's instructions say Simpler lines go "under 6. What next" but never say under which heading. F149's thread had already decided that a project's own fixes go under Product. The instructions will now say Product, and Softfield's own version will say Factory. With point 2 also in place, the review page also shows the line under the right heading.
>    Action: Ticket f377-02 (lead: runner/prompts.py is protected).
> 4. **The Stampu refactor gets its Plant button back on M30's review**: Once f377-01 lands, M30's review page shows this line as a Stampu idea. Nothing from it has been planted on Stampu, so its plate offers Plant again, and one press puts it on travel-companion's board. I didn't plan code to move the card across on its own: that would be a one-off runner step kept forever, to save one press on a 10-line refactor. Planting from a Softfield thread only works on Softfield's own board, so I can't put it on Stampu from here.
>    Action: Nothing to queue: after f377-01, the line's Plant button on M30's review sends it to Stampu.
> 5. **No mock-up**: The plate looks the same as before. Only the board it plants on changes.
>    Action: Nothing.
>
> Proposals:
> - F377: a review's Simpler: line plants on the board whose code it names (plan)
