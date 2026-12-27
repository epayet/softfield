# F446: Split the oversized test files by what they test

The planning thread behind F446's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:58

> Plan this card.

## The lead, 2026-12-26 15:53

> This reply drafts a rule change (ADR 68) and a plan of thirteen lead tickets. Pre-flight finds nothing wrong with them beyond ADR 68 not being accepted yet. No code or test has moved.
>
> 1. **Five files here, not six**: F445, Split the runner's three oversized modules by what each part does, already plans to bring the requests' test file under the limit, because its tests move with its code. This card takes the other five: the scheduler's, the Overview's, the app's, the planning desk's and the board's.
>    Action: Nothing to do.
> 2. **Does the 'one test file per module' rule need to bend?**: Only for one file. The app's test file has 6,163 lines for a module of 523, and by my count about 4,000 of them test no Python: the top bar and menus, the notifications script, the style sheet. The check accepts no other place for them. So I propose that a page's script, style sheet or template counts as a module and gets its own test file. The other four files can be split without bending anything.
>    Action: An ADR with that one change to the check.
> 3. **The scheduler's test file can be split after all**: Your note says it is big because tests that drive the scheduler stay with it. That was a decision of F290, Split runner/loop.py into one module per job kind, not a real limit. Many of those tests run the queue only to see what one job does: a developer's attempt, a checkpoint, a planner's reply, a wait for Claude. I'd move each to that job's test file, which should take the scheduler's from 11,252 lines to about 3,000.
>    Action: Five move tickets, after a short check of the plan.
> 4. **Part of this waits for the runner split**: The last six tickets wait for the final ticket of F445, Split the runner's three oversized modules by what each part does, whose plan you haven't approved yet. If you turn that plan down, these six would wait for good and I'd have to rework them. The first seven don't need it.
>    Action: Tell me here if you decide against F445's plan, and I'll rework the last six tickets.
> 5. **Where I'd put it on the board**: 74 ready tickets name one of these five test files, and each move corrects the tickets that name what it moved. Going early also gives those tickets smaller files to read, which should help the local developer most. The cost is that your feature cards wait behind roughly three hours of moves.
>    Action: I recommend placing this card right after F445, near the top of the board.
>
> Proposals:
> - A test file may be named after a page's script, style sheet or template (adr)
> - Thirteen lead tickets: move the tests of five files to the code they are about (plan)

## The lead, 2026-12-26 18:45

> Approved by the owner on 2026-12-26: approved plan/f446: queued f446-01-tests-named-after-scripts, f446-02-base-page-tests, f446-03-meters-own-module, f446-04-away-own-module, f446-05-plant-box-tests-to-coming, f446-06-blocked-own-module, f446-07-developers-view-own-module, f446-08-replan-before-the-scheduler, f446-09-planner-job-tests, f446-10-review-job-tests, f446-11-developer-job-tests, f446-12-lead-job-tests, f446-13-waits-tests; F446 goes last on the board

## The runner, 2026-12-27 02:33

> f446-01-tests-named-after-scripts blocked: the lead ticket changed nothing.
> Its work is on task/f446-01-tests-named-after-scripts; its run's logs are in .softfield/var/runs/20261227-022831/f446-01-tests-named-after-scripts.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-27 02:35

> I reworked the blocked ticket and moved one step of it into the ticket after it. Pre-flight finds one thing, the blocked copy still in its folder, and approving removes that before its own check.
>
> 1. **What went wrong**: My plan was wrong, not the work. The ticket changed the test-naming check and Softfield's own setting for it in one step. The checks always run the released code, on the ticket's own settings. So the old check read a setting written in the new form, and failed every dashboard test file. The job had built everything and every other check passed. It then undid its work and explained why, so its branch holds nothing to keep. It cost $0.57 and 4 minutes.
>    Action: Nothing to do; the cause is written in the card's doc.
> 2. **The fix: the check first, its setting one ticket later**: The blocked ticket comes back and only teaches the check to read a list of folders. Softfield's setting stays as it is, so the released code can still read it. The runner restarts on the new code when that ticket is merged. The next ticket, which moves the top bar's, notifications' and style sheet's tests, then changes the setting before it moves anything. There is no extra ticket, and the other eleven don't change.
>    Action: Two tickets changed: the blocked one reworked, the next one given the setting and the one-line rule in AGENTS.md.
> 3. **The block hid the reason**: The job said exactly why it stopped and how to fix it, but the desk only said "the lead ticket changed nothing". F277, A project's setup goes before every other job the runner could pick, noted the same thing about its own blocked ticket. The job's own words would tell you at once whether a block is serious.
>    Action: If you want it, plant this: "When a lead ticket is blocked because it changed nothing, show the job's own last words as the reason on the desk and on the card's thread, cut to a few lines, instead of only 'the lead ticket changed nothing'."
>
> Proposals:
> - Teach the check first, change its setting in the next ticket (replan)
