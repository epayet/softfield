# F447: Remove the import cycles between our own modules

The planning thread behind F447's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:58

> Plan this card.

## The lead, 2026-12-26 16:00

> This reply drafts a plan of fourteen lead tickets. F447's tickets pass pre-flight, and no code has moved.
>
> 1. **What gets removed**: The check allows 78 imports inside functions today: 38 in the runner and 40 in the dashboard. This plan removes 74, and F445, Split the runner's three oversized modules by what each part does, removes 2 more. The last 2 stay on purpose: they load the dashboard's app only for the commands that need it. Fifteen of the 74 need only a small function moved, or no move at all, because the cycle they were written for is gone.
>    Action: Twelve move tickets, plus two short checks of the plan on the way.
> 2. **The milestone module, your starting point**: It does three jobs: reading a card's doc, finding which reviews are due, and running a review. Only the last one needs the scheduler, and nothing below imports it. Moving the first two into their own modules removes 17 imports in two tickets.
>    Action: The third and fourth tickets, right after the small ones.
> 3. **The dashboard needs one new rule**: Every page draws the top bar. The top bar needs the desk, the floor and the running jobs, and the modules that count those also draw pages. So I'd separate the two: a module that counts never imports one that draws a page. Six pages get a module of their own, such as the Overview's page beside the Overview's counting. This is a change to the dashboard's layout, so say so if you'd rather keep a page and its counting in one file.
>    Action: Seven tickets, and one sentence in `AGENTS.md`.
> 4. **Every runner command loads the web server today**: A comment in the code says FastAPI loads only for the dashboard command. That is no longer true: the runner's prompts read the weekly numbers from the Reports page's module, which loads the whole app. Separating that page from its numbers fixes it.
>    Action: Covered by the Reports page's ticket.
> 5. **It waits for two plans you haven't approved**: The runner's part starts after the last ticket of F445, Split the runner's three oversized modules by what each part does. The dashboard's part also waits for F446, Split the oversized test files by what they test. Both move the same code, so going first would mean doing work twice. If you turn either plan down, these tickets would wait for good.
>    Action: Tell me here if you decide against either one, and I'll rework this plan.
> 6. **Cost and risk**: From the two earlier splits of this kind, I expect about $20 to $40 and three hours of jobs, with nothing new to see on screen. The main risk is a test that still replaces a function in its old place and so checks nothing. The tickets name the known cases, and no test may change beyond its imports and those targets. Many ready tickets name a file that changes here, and each move corrects the ones it affects.
>    Action: Nothing to do.
> 7. **All of it, or the runner first?**: The check has been on for less than a day and has blocked no job yet, so this prevents future blocks rather than fixing a current one. The dashboard's half is the longer one, but page tickets are the likeliest to be blocked. The plan can also stop cleanly after the runner's half. I recommend the whole plan, placed right after the two splits.
>    Action: Pick one on the plan's last key point.
>
> Proposals:
> - Remove the import cycles between our own modules (plan)
