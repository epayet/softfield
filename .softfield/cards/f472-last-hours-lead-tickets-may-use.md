# Milestone F472: The "Last hours" plate says Claude may use its whole reserve, in one line

> **State:** ready · **Origin:** owner
> Planted by the owner on 2026-12-28.

## Notes
"Last hours
lead tickets may use the whole reserve, until Mon 28 Dec 16:00
what's left at the reset is lost" the last line is useless and noise. It's not only lead tickets may use the reserve bu also dev tickets use Claude as well now I think?

## Expected outcome
In the last hours of Claude's week, the plate under its meter says "Claude may use its whole reserve, until Mon 28 Dec 16:00", with no line about what is lost at the reset.

## Done when
- On the Overview and Planning, the "Last hours" plate says Claude may use its whole reserve, and until when; it no longer names lead tickets alone.
- "what's left at the reset is lost" is gone from both pages.
- "Claude takes developer tickets too" still shows under it, only while there is room to spare.

## How to test
In the last 17 hours before Claude's weekly reset, open the Overview and Planning and read the plate under Claude's week.

## What the code says (2026-12-28)
- **The plate** is the `last` branch of `pace_plate` in `factory_dashboard/templates/_partials/allowance_bar.html`, called by the Overview and Planning.
- **Developer tickets do use the reserve:**
  - Attempt 3 goes to the first agent `[roles] last-attempt` lists that Claude's real limit permits (`_first_listed` in `runner/router.py`), at any time of the week. From the evening of 27 December, Sonnet took four, at 86%, 86%, 90% and 92% of the week, each "using the reserve".
  - Attempts 1 and 2 go to Claude only with room to spare: in the last 10%, at least 15 points left (`claude_room` in `runner/waits.py`, ADR 66). At 96% used there is none, so Qwen takes them.
- **What is special to the last hours** is lead tickets: `lead_hold` in `runner/allowance.py` lets them use the whole week without going last (ADR 44, ADR 50).

## Decisions
- **D1 One line that is true for every job:** "Claude may use its whole reserve, until …". Ruled out: "lead and developer tickets may use the whole reserve", because a developer ticket's first two tries stop using Claude at 15 points left.
- **D2 The small line** shows only with room to spare, and says "Claude takes developer tickets too". A full week keeps "everything waits for the reset".
- The runner's rules don't change. Nothing is added, so nothing becomes removable but the words.

## Related tickets
f440-16 and f451-03 edit the same macro and keep this plate's words as they find them. Any order works.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | last-hours-in-one-line | D | 1 | – | D1, D2 |

## Before and after
- `/`
- `/planning`
