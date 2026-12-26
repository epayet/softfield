# Milestone F398: Simpler lines from reviews gather on one clean-up card, three at a time

> **State:** done · **Area:** factory · **Origin:** review · **From:** M50 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f398-let-one-card-gather-several-small-start`. Report: [`.softfield/reviews/f398-let-one-card-gather-several-small.md`](../reviews/f398-let-one-card-gather-several-small.md).
> Planted by the owner on 2026-12-16.

## Notes
Let one card gather several small "Simpler" notes from reviews of the same project, so a one-line clean-up doesn't need its own plan, run and review. From M50's review.

## What happened
Every `> Simpler: …` line a review writes (ADR 52) becomes a card of its own when the owner presses a Plant button on its plate, each with its own planner job, developer run, review and sign-off.

- **How many:** 33 cards so far whose key says `simpler` (metrics `milestones`, 2026-12-16): 15 on Softfield, 18 on travel-companion. Most are one ticket of 6 to 60 lines.
- **What one costs:** between $0.67 and $1.89 in Claude jobs, mostly about $0.85 (M31 $0.85, M32 $0.73, M33 $0.67 for 6 lines, M49 $0.94, M50 $0.82 for 10 lines). On top: one owner sign-off each.
- **They chain:** a clean-up's own review writes new `Simpler:` lines on the files it touched. M44's review gave M49 and M50 the same morning; M49's gave M51 (4 lines, $0.37 for its plan so far). All three were pressed "Plant and build" (requests 2535, 2536, 2552).
- **The path today:** the plate (`factory_dashboard/templates/_partials/idea.html`) sends a `plant` request with `{text, ask, area, from, build}` (`idea_vals`, `factory_dashboard/milestones.py`); the runner's `_plant` (`runner/requests.py`) writes a new idea card, and with `ask` or `build` queues the card's first planner message. `review_ideas` already marks a `Simpler:` line and sends it to the review's own project (F377 D1, built by f377-01).

Ruled out:
- **The review fixes old complexity itself:** ADR 52 decided older complexity is no finding and no ticket, so a review doesn't widen past its milestone.
- **A new card field or table to mark the gathering card:** a fixed title and slug do it, with the slug loop `_plant` already has.

## Expected outcome
On a project's review page, a `Simpler:` plate offers one button, "Add to clean-ups". Pressing it adds the line to the project's open "Clean-ups from reviews" card, with no Claude job. When that card holds three lines, the runner sends it to the lead to plan and build, as "Plant and build" does: one plan, one run, one review and one sign-off for three clean-ups. The next line starts a new clean-up card.

## Done when
- a `plant` request whose text starts with `Simpler:` adds the line to the project's open clean-up card, or plants a new "Clean-ups from reviews" card when none is open, and queues no planner job
- the third line on a card queues its first planner message with build, as "Plant and build" does; the fourth goes to a new card
- the same line twice is "planted already" and writes nothing
- a `Simpler:` plate shows "Add to clean-ups" and "Edit first" only; once added it reads "M52 Gathered · open its thread"; other plates are unchanged
- the planner plans a clean-up card as one ticket per line (two lines on one file share a ticket), marked `refactor: true` where the behaviour stays, with no mock-up
- all gates pass

## Decisions
- **D1. The clean-up card is an idea card titled "Clean-ups from reviews".** Slug `clean-ups-from-reviews`, then `-2`, `-3`… as `_plant` already names a taken slug. A project's **open** clean-up card is the first of those that is still `idea`, holds fewer than three gathered lines and has no planner thread yet (`metrics.thread_cards`). No new field, setting or table.
- **D2. A gathered line is one bullet under Notes:** `- Simpler: … From M50's review.`, the plant's text as sent. The card is committed alone, "M52 gathers a clean-up" (or "M52 planted" for a new one), and the result is `planted <path>` as today, so the plate's state code (`_update_idea_state`) needs no change. A line the card already holds (`planner.holds`) is "planted already". One function decides that a text is a `Simpler:` line, in `runner/planner.py` (`is_simpler`), and `review_ideas` calls it too.
- **D3. The rule is the line, not the button:** any `plant` whose text starts with `Simpler:` gathers, whatever its `ask` and `build` say. The third line always queues the build message: pressing "Add" is the owner's go.
- **D4. Three lines, a constant** (`GATHER = 3` in `runner/planner.py`), not a setting. A card stuck at one or two lines stays an idea on the board, and the owner can send it from its thread like any other idea; once it has a thread it stops gathering.
- **D5. The planner's brief gets one sentence** (`PLANNER` in `runner/prompts.py`): a "Clean-ups from reviews" card is planned as one developer ticket per line (two lines on one file share one), each `refactor: true` (F366) when it keeps the behaviour, no mock-up, and Done when is each line's change.
- **D6. The plate** (`_partials/idea.html`): a `Simpler:` idea shows one "Add to clean-ups" button (the `build` style, sending `{text, area, from}`) and "Edit first"; once planted it reads "<key> Gathered · open its thread". The picture to build: `.softfield/cards/f398-mockup/clean-up-plate.html`.
- **Builds on** `_plant`'s slug loop, the "Plant and build" message (ADR 57) and F377's `Simpler:` routing. Adds a constant and a title, no mechanism: nothing becomes removable. The three Plant buttons stay for every other idea.
- **Not an ADR:** ADR 52 already says what a `Simpler:` line is and ADR 57 how a plant builds on its own; this only lets three lines share one card.

## Before and after
- `/milestones/m44-i-get-asked-whether-i-liked?project=travel-companion`
- `/milestones/m49-simpler-in-stampu-remember-py-find?project=travel-companion`

## Tickets
- f398-01-simpler-plants-gather (lead): D1–D5, the runner's side and the planner's sentence.
- f398-02-clean-up-plate (developer): D6, the plate. After 01: it calls `is_simpler`.
