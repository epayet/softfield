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
