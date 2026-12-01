# F328: Count the blocked tickets in away() from their list, not a second query

The planning thread behind F328's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 16:28

> Simpler: in `factory_dashboard/queries.py`, `away()` counts the blocked tickets in one query and lists them in another; take the count as `len(blocked_ids)` and drop the counting query, about 5 lines. From F316's review.

## The lead, 2026-12-01 17:50

> I checked the code, and your note is right: `away()` runs a count query and a list query on the same blocked tickets. I've drafted one small developer ticket to drop the count, and it passes the ticket checks.
>
> 1. **The second query is redundant**: In factory_dashboard/queries.py, away() runs `SELECT COUNT(*)` on blocked tickets and then `SELECT t.ticket` with the same filter. Taking the count as len(blocked_ids) gives the same number with one query less, and nothing on screen changes.
>    Action: One developer ticket, f328-01-blocked-count-from-the-list: it is small, unprotected and follows the code beside it.
> 2. **The blocked field stays**: I'd keep Away.blocked rather than remove it. The away panel's template and away_every() both read it, so removing it would touch two more places for nothing. The ticket only changes what fills it.
>    Action: Written as D1 in the card doc.
> 3. **No mock-up**: The away panel shows the same count as before, so there's nothing to draw.
>    Action: Nothing.
>
> Proposals:
> - F328: Count the blocked tickets in away() from their list (plan)
