# Milestone F327: A planted idea plate keeps the words you planted

> **State:** done · **Area:** factory · **Origin:** review · **From:** F302 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-02. Base: git tag `f327-when-i-plant-an-idea-with-start`. Report: [`.softfield/reviews/f327-when-i-plant-an-idea-with.md`](../reviews/f327-when-i-plant-an-idea-with.md).
> Planted by the owner on 2026-12-01.

## Notes
When I plant an idea with my own words, show my words on the planted plate too, so the review's page remembers what I changed and not only what the lead wrote. From F302's review.

## Why
F302 lets the owner change a review idea's words before planting it, but once planted the plate quotes the lead's words again: what the owner asked for lives only in the new card's notes, one tap away, and is lost from the review's page.

## Outcome
A plate planted, on its way or refused with the owner's own words shows those words, tagged "your words", with the lead's first line under them. A plant sent as the lead wrote it looks as it does today.

## Done when
- a plate planted with changed words quotes them in full, line breaks kept, tagged "your words", with "The lead wrote: …" under them
- the same on a plate on its way (after a reload too) and on a refused one, whose Edit first opens with the words sent
- a plant sent unchanged, or changed only in spaces, a final full stop or the "From …'s review." line, draws the plate as today

## Decisions
- **D1. The words come from the plant request, not a new store.** `review_ideas` already finds each idea's latest `plant` request (`owner_requests`, by `from`, else by text); `Idea` gains `sent: str | None`, read from that request's `value.text`. No table, column or runner change; the metrics database (backed up daily) already holds every plant's words.
- **D2. "Changed" means changed in substance.** The trailing "From <key>'s review" line (with any dots) is removed, then the words are compared with the idea's text under `_normalise_idea_text`. Equal → `sent` is None and the plate draws as today. So F302's idea 1 (F326), where only "..." was added to the source line, stays as it is.
- **D3. The source line is left off the plate.** The plate sits on that review already; the card's notes keep it.
- **D4. One partial, F302's pieces.** `_partials/idea.html` reuses F302's `yours` tag, `.lead-words` line and quote; one CSS rule (`.idea q.mine`, `white-space: pre-line`). The thread's review, the milestone page's sheet and F59's report all draw it.
- **D5. A refused plate's Edit first starts from the words sent;** Put them back still gives the lead's.
- **Builds on** F302's plate and F164's `review_ideas` matching; adds a field only, makes nothing removable.
- **Beside F326** ("Idea plate: test still plantable once"), which reworks the same partial's if/elif/else: whichever runs second works on main as it then is; neither waits for the other.

## Before and after
- `/planning/f290`
- `/milestones/f290-runner-loop-py-is-6-500`

## Tickets
- `f327-01-planted-plate-keeps-your-words` (developer)
