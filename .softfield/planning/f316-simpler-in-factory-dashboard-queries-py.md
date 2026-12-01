# F316: Make away() read its jobs once, one record per ticket

The planning thread behind F316's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-27 07:29

> Simpler: in `factory_dashboard/queries.py`, `away()` walks its jobs four times (last job, attempts, first start, and each merged ticket's developer outcomes rescanned per row); one pass building a record per ticket would save about 20 lines and the per-row rescan. From F132's review.

## The lead, 2026-11-30 17:06

> I checked the code: the owner's notes are right, and the refactor is worth doing. I drafted one developer ticket and propose running it before F263's away-rows ticket.
>
> 1. **The finding holds, and there is a fifth cost**: In `away()` (`factory_dashboard/queries.py:1191`), the jobs list is walked three times: last ended job, developer attempts, earliest start. A second query fetches each ticket's kind. Then, for every merged row, all of the project's jobs are scanned again to get its developer outcomes. One query that also carries the ticket's kind, plus one loop that fills a small record per ticket, removes all of that. The page and the `AwayTicket` fields stay the same.
>    Action: Ticket f316-01-away-one-pass, for a developer: small, not protected, and the existing away tests already cover every label ("1st try", "after N developer attempts", "lead ticket", finished and took).
> 2. **Run it before F263's away rows**: f263-03 (F263, Show the lead's direction to a developer's last attempt on the Overview) adds one more per-ticket fact to `away()`: the latest direction and the attempt it came before. If this refactor lands first, that is one more field in the record. If not, it becomes a fifth walk over the jobs, and this ticket has to undo it.
>    Action: Once approved, drag F316 above F263 on the board.
> 3. **Its savings are small, so it stays a one-ticket card**: The page lists at most a day or so of tickets, so the speed-up is small. The real gain is code that is easier to read and extend. It doesn't justify more than one ticket, or a mock-up: nothing on screen changes.
>    Action: Nothing.
>
> Proposals:
> - One pass over the jobs in away() (plan)
