# Milestone F456: The weekly report says who is steering: your ideas against the factory's

> **State:** done · **Origin:** review · **From:** F299 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-28. Base: git tag `f456-in-the-weekly-report-show-how-start`. Report: [`.softfield/reviews/f456-in-the-weekly-report-show-how.md`](../reviews/f456-in-the-weekly-report-show-how.md).
> Planted by the owner on 2026-12-26.

## Notes
In the weekly report, show how many of the week's new cards were my own ideas and how many the factory suggested, and how many of those I edited or turned down, so I can see who is steering.

## Expected outcome
Each weekly report has one bullet on who is steering: how many of the week's new cards were the owner's own ideas, how many the factory suggested, and how many suggestions the owner edited or turned down, beside the week before's.

## Done when
- the weekly report's brief gives, for the whole factory and for each project, the week's new cards by who had the idea, the suggestions edited and the ones turned down, beside the week before's (f456-02)
- clean-up lines from reviews are given apart, so they don't pass for ideas (f456-02)
- the brief asks for one bullet with those numbers under What changed, and the asks on last attempts and lead tickets take one bullet each (f456-02)
- a card planted from a weekly report's idea says the report suggested it, on its page and its thread, not "Your note" (f456-01)
- all gates pass

## What I found (2026-12-26)
- **The numbers are recorded already**, in `owner_requests`: a `plant` whose value has a `from` is a suggestion (a review's idea `f299/5`, a weekly report's `report-2026-12-14/1`, or `projects`); one with a `subject` is a seed the lead wrote; any other is the owner's own. `edited: true` is in the value, and `turn_down` requests name the idea they answer. The database has no origin on `milestones`; the card's header has it (F299, A card says when the factory suggested it).
- **This week so far** (21 to 26 Dec, every project): 55 new cards, 20 the owner's own, 35 suggested (31 from reviews, 4 from the lead). 14 of the 31 are clean-up cards, holding 38 `Simpler:` lines. The week before: 36 new cards, 17 the owner's own, 19 from reviews.
- **Edits are only recorded since about 26 Dec:** `edited` is sent by `ideaSendWords` in `factory_dashboard/static/idea.js`; no plant in the database carries it yet, though some older ones have the owner's words after the idea. Earlier weeks' edits therefore read 0.
- **No idea has been turned down yet:** the button is new (F357, Turn down a review's idea); there is no `turn_down` request in the database.
- **A gap in F299:** `plant_origin` in `runner/planner.py` doesn't know a weekly report's idea and calls it the owner's, so its card would say "Your note". None has been planted yet.
- **Imports:** `runner/prompts.py` imports `factory_dashboard/reports.py`, so `reports.py` can't import `runner/planner.py` at its top. The count goes in `runner/review_job.py`, beside `idea_answers`, which already reads both kinds of request.
- **The brief is filling up:** What changed holds at most six bullets, and the asks on last attempts, lead tickets and F454 (how many developer tickets Claude took) can take five of them.

## Decisions
- **D1. A new card counts once,** in the week of the first successful plant that names it, in the project it was planted in. A clean-up card that gathers more lines later isn't new again. A refused, cancelled or "planted already" request counts for nothing; a card since merged or removed still counts. Cards no request made (the runner's set-up card, one written in a terminal) aren't counted.
- **D2. Who had the idea** comes from `planner.plant_origin` and the request's `subject`, the rule that writes the card's header: never a second copy of it. Suggested means anything but the owner's: a review, a weekly report, the lead, the Projects page.
- **D3. Clean-up cards are named apart:** "35 suggested, 14 of them clean-up cards holding 38 lines". They are housekeeping, and would make the factory look as if it steered more than it does.
- **D4. Turned down stands beside the cards, not among them:** a turned-down idea never became a card. The idea's latest answer decides, as F357 says, by the same reader as f357-04's. An idea with no answer isn't counted (F357 D5).
- **D5. The joint:** `Steering`, a dataclass in `factory_dashboard/reports.py`, is a field of `Week` that only `report_scopes` fills, for every scope and its week before, from a function in `runner/review_job.py`. The Reports page doesn't compute it, as with `Week.lead`.
- **D6. One bullet, and room for it:** the ask is for the whole factory's section only. `LAST_ATTEMPTS` and `LEAD_SPLIT` go from "one or two bullets" to one each.
- **D7. Text only:** no tile, no graph, so no mock-up. f456-01 brings back a look F299 already drew.
- **D8. A report's card says so:** `**Origin:** report · **From:** 2026-12-14`, the Monday of the report's week. The sentence "From the report of the week of …" that its plant adds to the note then goes, except on a `Simpler:` line, whose card gathers several sources.
- **Builds on** F299's origin, F357's turn-downs and F59's report. **Makes removable:** the added sentence in D8 (f456-01).

## Tickets
- f456-01-report-ideas-name-the-report (lead, 2): D8
- f456-02-who-is-steering (lead, 3): D1 to D6, after f456-01, f357-04 and f454-01, which change the same brief
