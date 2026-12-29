# Milestone F476: The pace flag is green only when well under the pace, yellow at normal pace

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2026-12-29. Base: git tag `f476-does-green-flag-mean-it-s-start`. Report: [`.softfield/reviews/f476-does-green-flag-mean-it-s.md`](../reviews/f476-does-green-flag-mean-it-s.md).
> Planted by the owner on 2026-12-28.

## Notes
does green flag mean it's under pace or normal pace? it's a bit confusing. i expect green flag to appear when under pace. when normal pace, show the yellow flag to show where it will become over pace and where the pace boundary is

## Outcome
A meter's flag says which of three states it is in: green when well under the pace, yellow when at normal pace, yellow with yellow stripes when over it.

## Done when
- 15 points or more under today's pace: green stripes up to a green flag
- closer than that: a yellow flag at today's pace and no stripes
- over the pace: the yellow flag and yellow stripes, as today
- the Overview, the Planning page and the History's "When it was picked" agree, on Claude's week and on Copilot's month
- "How to read the allowance" says what each flag means, in no more words than today
- nothing else is written: no new line, plate or hover title, and at normal pace today's pace stays drawn, not written

## Before and after
- `/`
- `/planning`

## What we know (2026-12-28)
- **Today green means "not over":** `window_pace` in `factory_dashboard/meters.py` has "on", "over" and "last". The `allowance_bar` macro draws green stripes for "on", and the CSS colours the post after them green. F437, Claude takes developer tickets while its week has room to spare, chose that at any distance (its D6).
- **When planted:** Claude's week was at 3% with its pace at 11%, 8 points under, so its flag was green with no "Room to spare" plate. Copilot's month was at 45% with its pace at 100%.
- **Last week, 21 readings about 10 hours apart** (21 to 28 Dec, the pace line worked out as 70% × (share of the week gone + 1/7)): 4 were 15 points or more under, 8 closer than that, 7 over, 2 in the last hours. So 8 of the 12 green flags would have been yellow.
- **15 points is already the rule** for "Room to spare": `allowance.ROOM`, read through `allowance.room`.
- **The green flag can show without the plate:** the plate also needs the 5-hour window to be free (`waits.claude_room`). The flag speaks for its own window's pace only.
- **Tests that pin today's green:** in `tests/factory_dashboard/test_meters.py`, 30% used at a 33% pace; in `tests/factory_dashboard/test_history.py`, 20% at 21% and 25%, and 11% at 25% (13.6 points under).

Ruled out: a second flag at 15 points under the pace, beside the pace's own (two posts on an 8-pixel bar on a phone, and the mark is there too); a new setting for the distance.

## Decisions
- **D1. A fourth state, "under":** `window_pace` answers "under" when the window isn't over its pace and `allowance.room` is at least `allowance.ROOM`; "on" is now only the normal pace. The number stays the runner's; the pages never write their own comparison.
- **D2. The macro draws `under-pace` for "under" only.** The post turns green only after that span, so at normal pace it is yellow with no CSS change.
- **D3. The lever keeps its rule:** with "keep board order" on, `claude_pace` answers "under" and "on", and still None over the pace or in the last hours.
- **D4. The legend names the flags:** a yellow flag line and a green flag line replace the "dashed post" and "thin green stripes" lines.
- **D5. No noise added** (owner, 2026-12-28: "Don't clash with the ticket that reduces noise, don't add noise"). F440, Say it once on every page, settled that under the pace today's pace is drawn, not written (its D9, built by f440-16). This card only changes a colour and takes stripes away at normal pace. The two legend lines and the History's key are reworded in place, not longer in total. The ticket waits for f440-29, which strengthens the tests of the same bar, and for f472-01, which edits the same template, so neither is undone.
- **Builds on:** `allowance.room` and `allowance.ROOM` (ADR 66), and F437's green stripes. **Makes removable:** nothing; no mechanism is added.

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | green-flag-only-with-room | developer | 3 | f440-29, f472-01 | D1 to D5 |

Mock-up, not opened in a browser yet: [`f476-mockup/three-flags.html`](f476-mockup/three-flags.html). The History's meters sit in a closed fold, so its page isn't listed under Before and after.
