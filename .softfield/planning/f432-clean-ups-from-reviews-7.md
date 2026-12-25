# F432: Clean-ups from reviews: checkpoint shadow, Ask the lead box, Plant box tests

The planning thread behind F432's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:06

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-25 09:15

> The three clean-ups are planned as three tickets, one per line of the card, and all three pass pre-flight. No page changes.
>
> 1. **The checkpoint's shadow goes**: The database confirms it: one shadow job, on 2 October, and none since. Its two functions, its role and its three tests go. Part of the code around it stays, because the stand-in checkpoint, the pre-review and the bench use it. The shadow's tests were also the only ones checking that a refused or failed read-only review is recorded, so the ticket adds a test for that on the pre-review.
>    Action: Ticket f432-01, for the lead, as the runner's code is protected.
> 2. **The old shadow job stays in your history**: The dashboard and the backfill keep the words "shadow checkpoint", so the job of 2 October still reads properly. The review prompt also keeps its name, since the bench uses it and two waiting tickets name it: f163-01 (F163, Give developers a browser-level check) and f431-02 (F431, Clean-ups from reviews: Overview counts and the two review prompts).
>    Action: Nothing: settled in the plan.
> 3. **Ask the lead: one quote, one open and close**: One function builds the quoted line and one opens and closes the box, the way Edit already works on the same plate. No test pressed this box's Cancel or checked that it closes after Send, so the ticket adds both.
>    Action: Ticket f432-02, for a developer.
> 4. **The Plant box's four tests become one**: The new test loads the page once and keeps every check of the four: the button's words, its class, the line under it and the lane switch off.
>    Action: Ticket f432-03, for a developer, tests only.
> 5. **Found on the way: Send on the quote alone sends the line twice**: If you press Ask the lead and then Send without typing anything, the message holds the quoted line twice. I read this in the code and didn't run it. Fixing it changes what the button does, so it isn't in this clean-up.
>    Action: To plant: "On a memory suggestion, keep Ask the lead's Send greyed out until I have typed something after the quoted line: today it sends the line twice."
> 6. **Found on the way: only the shadow dropped stray files**: The shadow threw away any file its agent left behind. The stand-in checkpoint and the pre-review don't: a stray file would go into their commit on main. Copilot runs read-only there, so its rules should stop such a write, and this would be a second guard. Removing the shadow doesn't make it worse, as those two never had the guard.
>    Action: To plant: "Before a stand-in checkpoint or a pre-review commits, drop any file its read-only agent changed, and say so in the run's notes."
>
> Proposals:
> - Three clean-ups: the checkpoint's shadow, the Ask the lead box, the Plant box's tests (plan)
