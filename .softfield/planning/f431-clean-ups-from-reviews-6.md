# F431: Clean-ups from reviews: Overview counts and the two review prompts

The planning thread behind F431's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:03

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-25 09:05

> Two tickets cover the three notes: two of the notes change the same file. No page and no prompt changes what it says.
>
> 1. **The two Copilot queries differ**: The note calls them near-identical, but they count different jobs. With a usage reading, the page counts jobs started since it, including one still running. With no reading, it counts only finished jobs. Merging them without care would change the number shown while Copilot's first job runs. One query keeps both rules, and a new test covers the running job. The unused wording goes.
>    Action: Ticket f431-01, for the developer
> 2. **A count replaces the sorted list**: "N tickets waiting and the runner is idle" only needs a number, so one count replaces about 90 lines. It still leaves out a ticket whose job was running when the runner crashed, as today; no test covered that, so one is added. Five tests of the old list's order and waiting reasons go with it. The order and reasons you see on the pages come from the runner's stored plan, which has its own tests.
>    Action: Same ticket, f431-01, since both notes change the same file
> 3. **The shared prompt text is written once**: The stand-in checkpoint and the pre-review will take the two kinds of fix and the answer's format from one text. A few words differ on purpose (a "merged" or a "done" ticket, and the pre-review also checks against the card), and those stay. No test read the pre-review's prompt, so one is added. The runner's code is protected, so this one is a lead ticket, not a developer's.
>    Action: Ticket f431-02, for the lead
>
> Proposals:
> - Three clean-ups in two tickets (plan)
