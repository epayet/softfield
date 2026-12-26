# Milestone F261: A short review on the card's thread, with the whole review one tap away

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f261-the-review-notes-on-the-planning-start`. Report: [`.softfield/reviews/f261-the-review-notes-on-the-planning.md`](../reviews/f261-the-review-notes-on-the-planning.md).
> Planted by the owner on 2026-11-17.

## Notes
The review notes on the planning sign off are a sub part of the whole review but it's a big part and when I look at the whole review I have to scroll down a lot. Keep the important info on planning conversation and then I can dig through the whole review

### From F370: Decisions made along the way don't belong to the planning… (merged by the lead on 2026-12-08)
Decisions made along the way don't belong to the planning sign off card, they belong in the whole review

## What we know (2026-11-17)
- The thread draws the review between "Your note" and the conversation, every part open: What changed, How to test, Decisions waiting for you (`_SHEET` in `factory_dashboard/thread.py`, the `{% if review %}` section of `factory_dashboard/templates/thread.html`). F251's is about 1,900 characters, the lead's latest message comes under it.
- "Decisions waiting for you" says "None." on every one of the last 12 reviews.
- F216, A shorter, consistent review page (ready), D13 adds "Decisions made along the way" to the thread's review, which makes it longer. Its f216-03 builds that; this card's 02 replaces it after.

## Expected outcome
A card's thread shows its review in one short plate: what it does now in two lines, whether its Done when is met, what needs the owner, Sign off, and a link to the whole review saying what's there. How to test folds, one tap away. Picture: `.softfield/cards/f261-mockup/thread-review.html`.

**Done when:** on a phone, F251's thread shows its review in under half a screen with the folds closed; a review with a decision waiting shows it open; an old review with no "In short" shows the first sentence of What changed.

## Decisions
- **D1. A new sheet section, "In short",** first in the sheet (`### In short`, before `### 1. What changed`): at most two lines, what the card does now and whether it matches the plan and mock-up. In `REVIEW` (`runner/prompts.py`) and `runner/instructions/lead.md`'s "Sign-off sheet"; `SIGNOFF_SECTIONS` in `runner/milestone.py` gains `"In short": "in_short"`. It is the review's own words, the one thing on the plate it writes for the thread.
- **D2. The thread's review plate, in order** (replaces F216 D13): Needs your answer (only when `decisions` doesn't start "none", open); In short (the `.in-short` plate the lead's messages use); Done when, as of now (F216 D3) as a tally ("3 met · 1 your check · 1 not yet") with only the Your check and Not yet lines written out; How to test as a closed `<details>` whose summary gives its step count; Ideas from this review (F164) as a closed `<details>` with their count, when there are any; Sign off; then "The whole review ›" as a tap, its gist naming what the card's page holds (What changed, "n decisions made along the way", what it cost). Decisions made along the way are never written out on the thread, only counted in that gist (owner, 2026-12-08, from F370: "they belong in the whole review").
- **D3. Fallbacks for old reviews:** no `in_short`: the first sentence of `changed` (up to the first `. ` or line end, Markdown stripped). No `done_check`: no tally. Nothing new is stored for old cards.
- **D4. The counts are the page's own** (as F216 D9): steps are the numbered or bulleted items in `how_to_test`, decisions the bullets in `along_the_way`. The card's page (`/milestones/…`) doesn't change: the whole review stays as F216 draws it.
- **D5. Who builds:** 01 lead (protected `runner/`), after f216-01 which rewrites the same prompt lines. 02 developer: a template, `thread.py` and CSS, following the lead message's `.in-short` plate and the thread's existing folds; after f216-03, which touches the same lines.

### Second round (2026-12-25, from the owner's sign-off comment)
The owner: "the checks met or not met and the quotes for the stuff I need to check is really unclear […] I never look at those anyway […] I'm interested in what changed how to test and ideas", and the memory suggestions are missing from the thread. Picture: `.softfield/cards/f261-mockup/review-folds.html`, with F420's real review. These replace the parts of D2 and D4 they name.
- **D6. No Done when count on the thread** (replaces D2's tally and its Your check lines). They stay on the card's page, in "What it was meant to do". One exception: a **Not yet** line still shows under In short, as "Not done yet", because signing off closes the card without it.
- **D7. What changed is back on the thread, as a closed fold** with its count of points, above How to test (replaces D2's "only behind the link"). The plate's order: Needs your answer, In short, Not done yet, What changed, How to test, Ideas from this review, Lessons and memory, Sign off, The whole review. The link's gist names only what the thread doesn't show: "Done when, line by line", the decisions made along the way, what it cost.
- **D8. "Lessons and memory", a closed fold:** the review's memory suggestions first, with the plates the Memory page and the card's page use, then its lessons. Its count is what waits for the owner ("1 to keep or drop"), else the lessons. Each quoted line is drawn once on the thread: memory lines here, ideas in their own fold. The card's page renames its Lessons fold the same (the only change to D4's "the card's page doesn't change").
- **D9. Every "Your check" is a step of How to test,** written by the review, since the thread no longer shows those lines; and a Done when line never points at another line or step.
- **Builds on** `sheet_memories`, `memory_plate`, `_to_html` and the thread's `details.part` folds. **Removes** `Review.tally`, `Review.checks`, the `.tally` styles and the memory plates drawn in place inside the thread's sections. No new module, table, setting or request.
- **Done when (second round):** F420's thread shows In short, then the closed folds What changed, How to test, Ideas from this review and Lessons and memory, with no "met" or "your check"; its memory suggestion can be kept or dropped there; a review with a Not yet line shows it.

What we found (2026-12-25):
- Of 345 stored sheets, 200 have a Done when check: 150 of them have a "Your check" line, 8 a "Not yet".
- 24 sheets hold a `> Remember` line, all of them in "How the work went" (`lessons`); F420's holds a `> Change`. `_review` in `factory_dashboard/sheet.py` renders only `changed`, `how_to_test` and `decisions`, so none ever showed on a thread. The Memory page does list every waiting one.
- Nothing tells the review to repeat a "Your check" under How to test (`REVIEW` in `runner/prompts.py`), so hiding those lines alone could lose one.
- The owner asked which "Your check" lines were ever worth it (2026-12-25). Found by comparing the reviews as first written with the owner's next message:
  - F256 (24 Nov): every measured line Met, the look left to the owner; they saw the words still sat at different heights, which became f256-02.
  - F122 (19 Nov): the first real project start; the plate appeared twice, which became f122-06.
  - F204 (24 Dec): the first install on another computer; it led to the ticket explaining Claude's folder question, and the owner's next questions to `softfield update` (f204-12).
  - Stampu's M17 and M18 (15 Dec): real use showed no map and no price check had ever happened. Their reviews as they stood then weren't read, so whether a "Your check" line asked for it is unknown.
  - Many other lines only say that something hasn't happened for real yet (F330, F331, F345). The owner never read the lines, so D9 (a step in How to test) is what keeps the useful ones.
- f261-02's two failed attempts came from older tests its ticket didn't name; f261-03 and f261-04 name the ones they change.

## Before and after
- `/planning/f420`
- `/planning/f216`
- `/milestones/f420-now-that-that-we-can-safely`

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | review-writes-in-short | lead | 2 | f216-01 | D1 |
| 02 | thread-review-short-plate | developer | 3 | 01, f216-03 | D2, D3, D4 |
| 03 | what-changed-fold-no-checks | developer | 3 | | D6, D7 |
| 04 | lessons-and-memory-fold | developer | 4 | 03 | D8 |
| 05 | your-check-is-a-test-step | lead | 2 | | D9 |
