# F413: Three clean-ups: one spend query, one menu list, one finish for Claude jobs

The planning thread behind F413's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-23 15:33

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-23 16:27

> Three tickets, one per clean-up. Nothing changes on screen.
>
> 1. **The spend query goes**: The note is right. The first query already gives developers a row at $0, so the second one can never add anything. An existing test guards that $0 row.
>    Action: Ticket f413-01, for a developer.
> 2. **The menu's pages are written five times, not four**: The test of the menu's fourth slot also lists all ten, so the ticket covers it too. The one list stays written by hand in the tests. If it were read from the app, the tests would no longer notice a page missing or out of order.
>    Action: Ticket f413-02, for a developer, tests only.
> 3. **One function writes a finished Claude job**: The three blocks differ in small ways: only one saves the log's path, and the review's leaves cached tokens empty. The new function keeps those differences, so the database holds what it held before, and a new test pins the review's and the probe's rows. A developer's attempt has a similar fourth block. I left it out because it stores other fields, and sharing the function would change what is saved.
>    Action: Ticket f413-03, for the lead, because the runner's code is protected.
> 4. **Found on the way: some Claude jobs never save their cached tokens**: When Claude makes a developer ticket's last attempt, the cached tokens it read aren't saved. All 49 such Sonnet jobs have none, so their token counts read too low. Their dollars are saved. This is a bug fix and changes what is stored, so it isn't in this plan.
>    Action: Suggested fix, ready to plant: "When Claude does a developer ticket's last attempt, save the cached tokens it read, as the lead's jobs do (`_finish_attempt` in `runner/session.py`). From F413's planning."
>
> Proposals:
> - Three clean-ups from reviews, about 60 lines less (plan)
