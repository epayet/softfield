# F453: Fewer commits: the runner's bookkeeping stops filling main's history

The planning thread behind F453's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:40

> The factory seems to make a lot of commits

## The lead, 2026-12-26 12:36

> You're right: 835 commits on main since 23 December, and nearly half are the runner's own bookkeeping. This reply drafts a plan with two tickets that removes about 330 of them.
>
> 1. **Yes, and nearly half of them say nothing**: Main got 835 commits since 23 December. 390 are the runner's bookkeeping: 177 session reports (many say "0 merged, 0 not"), 153 "ticket done, merged as…" and 60 "milestone verdict". About 227 are the work itself, and about 210 are your own acts and what follows from them (planted, named, approved, signed off). They don't slow the factory down; the cost is a history that is hard to read.
>    Action: Remove the bookkeeping commits: about 330 of the 835 would not have been made, 4 in 10.
> 2. **A merged ticket becomes one commit**: Today the code is merged in one commit, then a second one moves the ticket to the done folder. Both go into the first. It also closes a small gap: a stop between the two could leave a merged ticket still marked ready.
>    Action: One lead ticket.
> 3. **Session reports stay on this machine, out of git**: A report is written each time the runner restarts or reviews, so nearly every ticket brings one. They would still be written, in a folder git ignores. The jobs, tokens and dollars are also in the metrics database, which is backed up daily. What would be only on this machine is each report's own notes and its list of existing tests a developer changed, which the review reads soon after. The old reports stay in git, because old reviews link to them.
>    Action: One lead ticket, after the first.
> 4. **I'd keep one commit for each thing you do**: Signing off six cards makes six commits, and they could be grouped into one. I recommend against it: sign-off tags, undoing a merge of two cards and a card's review rounds each look for their own commit, and "F261 signed off" is a line worth reading in the history.
>    Action: Nothing, unless you want them grouped.
>
> Proposals:
> - Fewer commits: the runner's bookkeeping stops filling main's history (plan)
