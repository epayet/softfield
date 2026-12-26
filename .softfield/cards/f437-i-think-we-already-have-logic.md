# Milestone F437: Claude takes developer tickets while its week has room to spare

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f437-i-think-we-already-have-logic-start`. Report: [`.softfield/reviews/f437-i-think-we-already-have-logic.md`](../reviews/f437-i-think-we-already-have-logic.md).
> Planted by the owner on 2026-12-25.

## Notes
I think we already have logic in place to use the allowance more towards the end of the week or less depending on pacing. I want to maximise my allowance usage if I have a lot left. Things like using sonnet instead of local dev for dev tickets or prioritising lead tickets rather than dev tickets in sole kind of under pace logic? Or maybe just towards the end in rush mode?

## Outcome
When Claude's week is well behind its pace, developer tickets go to Sonnet instead of the local model, by themselves, so the allowance is used before the reset. When the week catches up, Qwen takes them again.

## Done when
- with Claude's week 15 points or more under today's pace, a developer ticket's first attempt runs on Sonnet, even with lead tickets ready
- closer than that to the pace, or past the 5-hour window's mark, Qwen takes it as today
- the board's order is the same either way
- the Overview and the Planning page say "Room to spare" while it is on
- a meter under its pace shows green stripes up to a green flag at today's pace, with the "keep board order" lever on too

## Before and after
- `/`
- `/planning`

## What we know (2026-12-25)
From the metrics database and the code:
- **Today's logic only slows Claude down.** Over the week's pace line lead tickets go last (`choose_ticket`, ADR 50). Under it, nothing speeds up. In the last 10% of the week the reserve opens (ADR 44 item 2), and that is all.
- **This week is unusual.** The meter read 72% at 00:32 UTC on 25 Dec and 0% at 00:37, with the same reset (28 Dec 16:00); the 5-hour window restarted too. The cause isn't in our data. At 09:35 it read 11%, against a pace line of 47%.
- **The other weeks run out.** The twelve weeks from 5 Oct to 21 Dec each reached at least 99% before the reset, most two to four days early.
- **A rush at the end can't catch up.** Adding up the 5-hour windows' peaks against the week's reading gives about 8 points of the week for one full window. The last 10% is 17 hours, three or four windows: 27 points or so.
- **Qwen's time is what costs.** One job runs at a time. Since 1 Dec Qwen held the line 214 hours for 328 developer tickets (39 minutes each); its attempts average 28 minutes, Sonnet's 4. On 23 Dec Qwen worked 16.7 hours and the week rose about 17 points; on 24 Dec, 9.6 hours and about 33 points.
- **Sonnet on developer tickets is cheap:** $0.44 a last attempt, $0.52 a lead ticket since 7 Dec. At about $4.2 a point of the week, the 42 ready developer tickets are about 5 points. The room is used by the lead work that fits in the time saved.
- **Why Sonnet never takes one today:** `[roles] developer` lists only Qwen on this machine, and `_lead_first` in `runner/router.py` refuses Claude while any lead ticket is ready (117 are).
- **Would it have fired before the restart?** Checked at three readings of this week: 6 points under the line on 22 Dec at 12:00 UTC, 3 under on 23 Dec at 08:00, 4 over on 24 Dec at 00:00. No.

For the green stretch (the owner's message, 2026-12-25):
- **A post under the pace exists today, in yellow** (`allowance_bar`), but only with the week's lever off: `claude_pace` in `factory_dashboard/overview.py` is None with it on, as it was that day. The lever test fixtures have the week over its pace (20% used against 10%), so they stay true.
- **At 10:22 UTC that day:** the week at 14%, the pace line at 48%, 34 points under. Copilot's month at 40% against 92%.
- **One macro draws every meter:** the Overview, the Planning page and the History's "When it was picked".

Ruled out: lead tickets first (a second order beside the board's, ADR 45), a rush at the end only, a new lever or setting, Opus on developer tickets, and parallel lanes (ADR 23, still Proposed) as part of this card.

## Decisions
Rules in [ADR 66](../adr/66-claude-takes-developer-tickets-when-it-has-room.md).
- **D1. One function says how much room:** `allowance.room(window, at)`, pure: the points a fixed window's usage is under `pace_line`, or under its whole capacity in its last 10%. `ROOM = 0.15` sits beside `SWEEP` and `MARGIN`: a rule, not a setting.
- **D2. One function says whether it counts now:** `waits.claude_room(cfg, windows, at) -> Room | None`, `windows` being `dispatch.Windows`. None when under `ROOM`, when `allowance.lead_hold` holds a window (the 5-hour mark and its switch, a rest, a full window), while a job is parked for a limit, with no reading of the week, when `[roles] last-attempt` lists no Claude agent, or where only Claude develops. `Room` carries the points and its words ("36 points under today's pace", or "32 points left before the reset"), so the runner and the pages say the same.
- **D3. Who takes it:** in `route_developer`, with room, a `developer` attempt picks from `[roles] last-attempt`'s list, first permitted first (`_last_attempt`'s way), and keeps the role `developer`. No machine setting changes.
- **D4. The order is untouched:** `choose_ticket` doesn't ask about room. `_sentence` says it when the board's order drives.
- **D5. The pages:** the plate is its own value beside `pace`, since `claude_pace` is None while the week's lever is on. In the last hours the "Last hours" plate gains the words instead of a second plate.
- **D6. Under the pace is green, over it stays yellow:** the `allowance_bar` macro draws a span `under-pace` from the fill to the post, thin green stripes (what is used stays solid green), and the post and flag after it are green. At any distance under the pace, not only from 15 points: that is the plate's rule. On every meter with a pace, Copilot's month and the History's too. With the week's lever on, `claude_pace` answers only when under the pace (over it or in the last hours it stays None). "on pace" becomes "under pace". No new token: `--good`.
- **Builds on:** `allowance.pace_line`, `allowance.lead_hold`, the last attempt's routing (F294) and the `pace_plate` macro. **Makes removable:** f4-13 (Sonnet as a step-up, never built), which f437-01 deletes.

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | claude-takes-developer-tickets-with-room | lead | 5 | – | D1 to D4 |
| 02 | room-to-spare-plate | developer | 3 | 01 | D5 |
| 03 | green-up-to-the-pace | developer | 3 | 02 | D6 |

Mock-ups, not opened in a browser yet: [`f437-mockup/room-to-spare.html`](f437-mockup/room-to-spare.html) (02) and [`f437-mockup/under-pace.html`](f437-mockup/under-pace.html) (03). The History's meters sit in a closed fold, so its page isn't listed under Before and after.
