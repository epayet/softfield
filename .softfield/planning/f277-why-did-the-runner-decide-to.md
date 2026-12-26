# F277: A project's setup goes before every other job the runner could pick

The planning thread behind F277's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-19 16:12

> why did the runner decide to pick a planner task rather than a setup task. setup is more important

## The lead, 2026-11-19 16:16

> I found the cause in the metrics and drafted one lead ticket to make setups go first. I couldn't open duck-ascii-test's run log, so the second reply's cause isn't proven yet.
>
> 1. **Why F275's reply went before the duck-ascii-test setup**: At 16:04:54 one batch of your requests started duck-ascii-test and queued my reply on F275. Softfield's turn applied that batch. The runner only reads the list of projects at the start of a round, so duck-ascii-test wasn't in this round yet. Softfield's turn then ran its own queued job, F275's reply (16:05 to 16:07). waifu-gallery's setup waited the same way this morning, behind F122's reply.
>    Action: Ticket f277-01: a turn that starts a project ends at once, so the next round reads the projects again and runs the setup first.
> 2. **F276's reply also went before the setup, which shouldn't have happened**: duck-ascii-test's session opened at 16:07:52, first in your projects' order (priority 1, Softfield is 5). Its setup should then have gone before Softfield's planner replies. F276's reply still ran first (16:08 to 16:10), and the setup only started at 16:10:37. I couldn't open duck-ascii-test's run log from here, so I don't know why yet.
>    Action: The same ticket finds the cause from that log, or rebuilds that round in a test first, and fixes it. The test must fail without the fix.
> 3. **Setup ahead of the fast lane too?**: I agree setup is more important, and I'd put it ahead of the fast lane as well. A setup takes about 2 minutes, you're waiting on the Projects page for it, and a fast-lane ticket can take 15 minutes or more. The other choice: setup right after the fast lane but before every planner reply, direction and ticket.
>    Action: D1 says before the fast lane. Tell me if you'd rather it went after it.
> 4. **Where it goes on the board**: It's one ticket for me (the runner's code is protected) and nothing changes on screen, so no mock-up. After you approve, it joins the board where you drop the card. Until it's built, a new project can wait about one planner reply behind Softfield's.
>    Action: Drag F277 up the board if you want it done soon.
>
> Proposals:
> - F277: a project's setup goes first (plan)

## The lead, 2026-11-20 22:55

> Approved by the owner on 2026-11-20: approved plan/f277: queued f277-01-setup-goes-first; F277 goes last on the board

## The runner, 2026-12-26 00:15

> f277-01-setup-goes-first blocked: the lead ticket changed nothing.
> Its work is on task/f277-01-setup-goes-first; its run's logs are in .softfield/var/runs/20261226-001130/f277-01-setup-goes-first.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-26 00:17

> The blocked ticket is reworked under the same name. Its only pre-flight message is the blocked copy, which the approval removes.
>
> 1. **What went wrong**: My ticket contradicted a rule you accepted later. It said a setup runs even while you have paused the factory. I wrote that on 19 November; six days later you accepted ADR 54, A pause holds everything, which says no setup starts during a pause. The lead noticed, stopped in under 3 minutes ($0.90) and changed nothing. One of the tests I asked for also couldn't be written: it had to fail on today's code, and it already passes.
>    Action: The ticket is corrected on both and comes back under the same name.
> 2. **Your pause holds a setup too**: This changes what you approved in the first plan. With the factory paused, a new project waits for your resume, then its setup goes first. I recommend keeping it that way: a pause means nothing runs, with no exception to remember.
>    Action: The plan's decision D1 and the ticket now say so.
> 3. **The problem you reported is still there**: The lead tried it on today's code. A setup still waits behind another project's reply when its project is lower in your order, or when that reply is starred. It goes first only when its project is at the top of your order. The reworked ticket puts it first in every case, ahead of the fast lane as you approved. Only a job you press Run this now on goes before it.
>    Action: The ticket's tests cover these cases, and a project started in the middle of another project's turn.
> 4. **Why F276's reply went first on 19 November stays unexplained**: I had promised to find out why the setup of duck-ascii-test was skipped a second time that day. The lead couldn't reproduce it, and the logs it could read don't say. I dropped the search: the new rule checks for a setup before anything else in each round, so that round would have run it whatever the cause was.
>    Action: Dropped from the ticket, and written in the card's doc.
> 5. **The Queue page shows the setup at the top**: The first ticket forgot the Queue page, which would have kept listing a setup below the fast lane while the runner took it first. The setup now becomes the first row of the "Fast lane" group, with its own reason. I drew no mock-up: one existing row moves up, only while a new project waits, and nothing is drawn differently.
>    Action: Added to the same ticket.
> 6. **A blocked ticket hides the reason the lead gave**: The lead wrote a clear explanation and a suggested fix, but you only saw "the lead ticket changed nothing". The runner uses that same fixed sentence every time, and it has blocked at least 10 tickets with it. It should show the lead's own last words. That is a separate idea from this card.
>    Action: Plant this if you agree: "When a lead ticket is blocked because it changed nothing, show the lead's own last message as the reason, on the desk, on the ticket's page and in the message to the planner, instead of only 'the lead ticket changed nothing'."
>
> Proposals:
> - F277, A project's setup goes before every other job: the blocked ticket reworked (replan)
