# F465: A review runs the tests in parallel, as every other check does

The planning thread behind F465's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 10:17

> Let a review run the tests in parallel: its brief gives a plain `uv run pytest`, which wasn't done after 10 minutes on F453, while the same tests with `-n 6` took 2 min 12 s (`check_line` in `runner/prompts.py`). -- I thought we had parallels tests already? Otherwise yes of course. Are tests slow again?

## The lead, 2026-12-27 11:56

> The tests are parallel and still quick; only the command in the review's brief was missed. The plan is one small ticket, which also replaces an older one asking for the same fix.
>
> 1. **Yes, the tests already run in parallel, except in reviews**: Since F71, the slow tests, the runner uses 16 workers whenever it runs the tests itself: the full check and the gates before a merge. A review is different: it types the command written in its brief, and that command leaves the workers out. So it runs one test at a time and hits the 10-minute limit on a single command. At least eight reviews have reported it.
>    Action: One lead ticket: the brief's command gets the project's workers. A project with no workers set keeps today's command.
> 2. **No, the tests aren't slow again**: The slowest full run before a merge was 117 seconds today. It was about 5 minutes in early November and 89 seconds on 1 December, so it has crept up by about half a minute this month. Before F71, the slow tests, it took nearly 20 minutes.
>    Action: Nothing now.
> 3. **An older ticket already asks for this, and this plan replaces it**: "Review suite fits one call" (bug-06) was queued on 17 November with F231, Triage the set-aside bugs, and a Remove button for the ones not worth a run. It is still #30 in line, and it quotes a brief that has changed since. I didn't merge this card into F231, because that card is about clearing out bugs and this fix is only one ticket on its list.
>    Action: The new ticket makes the fix and removes the old one from the queue.
> 4. **I'd run it first**: This card is near the end of the board, so left there the older ticket would run before it and this one would find its work done. The fix is small, and every review until then can lose 10 minutes on a test run that doesn't finish.
>    Action: Put this card at the top of the board when you approve it.
>
> Proposals:
> - A review runs the tests in parallel, as every other check does (plan)
