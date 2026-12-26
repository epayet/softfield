# F441: Clean-ups from reviews: dollar format, unused clog numbers, the runner's round

The planning thread behind F441's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:23

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-26 12:08

> The three clean-ups are planned as three tickets: one for a developer and two for the lead, since those change the runner. All three pass the ticket check, and nothing changes on any page.
>
> 1. **Dollars: there is a third copy, and it writes losses wrongly**: Your note names two copies. The weekly report's brief to the lead has a third one, with no case for a loss: a week that lost money reads "$-31.48" instead of "-$31.48". One function now serves the pages, a milestone's report and that brief. It lives with the dashboard's queries, not in the dashboard's app file as today, because the runner would otherwise load the whole web server to write a report.
>    Action: A lead ticket, with a test for a week that lost money.
> 2. **The floor's clog numbers are used by nothing**: No page, script or other module reads them, yet they are worked out each time the floor's data is built. Removing them takes out about 170 lines of code and 160 of tests, more than the note's 120. The red "waiting" sign on the floor and the Overview's strip uses the same word but other code: it stays as it is.
>    Action: A developer ticket that only deletes.
> 3. **The runner's round: one loop in place of six**: The setups, the fast lane, the starred replies, the queued jobs and the two ticket passes go through one loop, in the same order and with the same rules during a pause. The Run this now loop stays apart: it checks again before each turn which row you named, so it isn't a copy. The existing tests already check the order, the pause and the restart, and none of them may change.
>    Action: A lead ticket.
> 4. **A related clean-up touches the same function**: F417, Clean-ups from reviews, renames the arguments the round passes to each project's turn. It isn't a repeat, and the two can run in either order.
>    Action: Nothing.
> 5. **One stale note for developers goes too**: The developers' notes tell them to copy an example test that no longer exists. The lead's dollars ticket removes that note.
>    Action: Part of the dollars ticket.
>
> Proposals:
> - Clean-ups from reviews: dollar format, unused clog numbers, the runner's round (plan)
