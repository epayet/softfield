# F393: Every merge runs the project's end-to-end tests, not only the review

The planning thread behind F393's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-14 23:22

> Run a project's end-to-end tests before a lead ticket merges (or in check-all when they're quick), so a ticket that breaks one is caught on its own branch instead of stopping the milestone's review later.

## The lead, 2026-12-15 01:30

> I've drafted ADR 63, the card's plan and one lead ticket. The ticket's only pre-flight problem is that ADR 63 is still Proposed, so the ADR has to be accepted before the plan can be approved.
>
> 1. **Why the review stops today**: Today a project's end-to-end tests run in one place only: at the start of each milestone review round. check-all is the check every merge waits for, and it never runs them. Yesterday video-game-guide's M11 review stopped on them at 19:51 and waited three and a half hours for you. By then ten things had merged: four lead tickets, one escalation's finish and five developer passes. No one could tell which of them broke the test. The same stop hit its M1 on 12-08, and Softfield four times in October.
>    Action: ADR 63, so check-all runs the end-to-end tests and every merge waits for them.
> 2. **All merges, not only lead tickets**: I'd go further than your note. Six of M11's ten merges weren't lead tickets, and developer passes are the likeliest to break a page. If the tests are in check-all, every merge runs them: a developer's pass, an escalation's finish and a lead ticket. The developer also sees the failure in its own check-all, instead of passing its check and then failing at the merge.
>    Action: Recommended: all merges (ADR 63 item 2). Other choice: lead tickets only, as your note says, which needs a separate gate in lead_job instead of a check in check-all.
> 3. **They're quick enough to run every time**: The only suite in the factory today is video-game-guide's. The whole run that ended in yesterday's stop took 75 seconds, so the tests themselves take about a minute. A developer attempt takes 10 to 60 minutes. Softfield and Travel companion have no end-to-end folders, so they pay nothing. A setting to leave slow suites out of check-all can wait for a project that actually has a slow one.
>    Action: None now (ADR 63 item 4).
> 4. **Risk: a flaky browser test now costs attempts**: Until now a flaky test cost one review stop. After this it can fail a developer attempt or block a lead ticket. If main fails the same test too, the existing rule for a broken main (F106) applies: the lead ticket waits with its work kept, and you get one 'main is red' item instead of a run of blocked tickets.
>    Action: None: accept the risk. If flaky failures show up, make a ticket to retry the end-to-end check once before failing it.
> 5. **The review keeps its own run**: The review still runs the end-to-end tests before round 1. It catches commits made outside the runner, such as yours or a checkpoint's, and costs about a minute. After this change, a stop there means something outside a ticket broke the tests.
>    Action: None: nothing is removed (ADR 63 item 5).
> 6. **One lead ticket, after F373**: f393-01 adds the e2e check to check-all, using the same function the review uses, and updates docs/workflow.md. It waits for f373-01 (F373, The review runs a project's end-to-end tests with the project's own command), so the check uses each project's own command from the start. It's a lead ticket because runner/ is protected. There's no mock-up: nothing on a dashboard page changes, only check-all's output gains an 'e2e' line.
>    Action: Ticket f393-01-check-all-runs-e2e, queued once you accept ADR 63 and approve the plan.
> 7. **Accept the ADR first**: The ticket's pre-flight check refuses it while ADR 63 is still Proposed, so Approve on the plan would fail until the ADR is accepted.
>    Action: Accept ADR 63 with the Accept button on this thread, then approve the plan.
>
> Proposals:
> - ADR 63: check-all runs a project's end-to-end tests, so every merge does (adr)
> - F393: every merge runs the project's end-to-end tests (plan)
