# F342: Split the card page, thread and conftest tests by page, as F143 did

The planning thread behind F342's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 00:04

> Split tests/factory_dashboard/test_milestones.py, test_thread.py and conftest.py by page

## The lead, 2026-12-03 07:47

> I've drafted the plan on the card: six move-only lead tickets, written the same way as F143's split, and all six pass `check-tickets`.
>
> 1. **Why now: these files are what F338 found filling the window**: test_milestones.py has 3,341 lines, test_thread.py 2,527 and conftest.py 2,507. F338, Developer attempts lose what they read when big files fill the window, traced f327-01's no-edit stop to the developer reading these three whole, which took its prompt to 100,277 tokens by step 2. F338 left this split to a card of its own, 'if the map isn't enough'. I'd do it anyway: the map only tells a reader where to look in a 3,300-line file, the file is still that long, and the lead reads these files too. F143's five move tickets cost $4.65 in all, so this one is cheap.
>    Action: The plan below.
> 2. **To split the tests, the code has to split too**: The layout gate allows only one test file per module, named test_<module>.py. A page's tests therefore need a module of their own. milestones.py (1,238 lines) holds two pages plus the review sheet and the text formatting, so it becomes four modules: milestones (the list), card (a card's page), sheet (a review's sheet, on the card's page and on the thread) and markup (turns the lead's text into HTML). thread.py is a single page, so it splits by part: the proposals on a thread get their own module. Nothing changes on screen and no test is edited beyond its imports.
>    Action: D1 and D2 in the card doc; tickets 01–04.
> 3. **conftest.py can't be split by page as such**: pytest reads one conftest per folder, and the gate allows no helper file beside it. So 'by page' here means: each data writer or fixture that only one test file uses moves into that file, and the conftest keeps what two or more files share. The alternative, a data_<page>.py beside each test file, would need the gate changed through an ADR. That's a bigger cost for the same reading gain, so I don't recommend it.
>    Action: D4; ticket 05.
> 4. **19 ready tickets name these files and get repointed**: As in F143 D5, each move updates every ready or set-aside ticket, and every worked example in developer.md, that names something it moved, in the same commit. Otherwise those tickets would send developers to the old file. Ticket 05 may only touch tests/, so the replan (ticket 06) repoints its fixtures. The replan also hands back to the developer any lead ticket that was the lead's only because it spanned milestones.py and thread.py.
>    Action: D5 and D6; ticket 06.
> 5. **Where to put it on the board**: The split only helps the tickets that run after it. I'd put F342 right after F338, Developer attempts lose what they read when big files fill the window. F338's tickets touch runner/ only, so the two don't collide. The six tickets run one after another because each one edits the same files.
>    Action: Drag F342 after F338 on the board when you approve.
> 6. **test_planning.py has grown back to 3,496 lines**: F143 split it to a 1,500-line target on 2026-10-29, and it has grown back past where it started. test_proposal.py is at 1,645. Nothing holds a split in place. I wouldn't add a gate, because it would block developers in the middle of a ticket. My recommendation is a card of its own, so this one stays a single theme. Text to plant: "Split tests/factory_dashboard/test_planning.py (3,496 lines) and test_proposal.py (1,645) again by page; and have the weekly report (F59) list every test file over 1,700 lines, so a split gets planted before the developers feel it." The alternative is to add both files to this card as tickets 07 and 08.
>    Action: Your choice: plant that text as its own card (my recommendation), or have me add it here.
> 7. **No mock-up**: Nothing on screen changes: every route, template and test stays as it is.
>    Action: Nothing.
>
> Proposals:
> - Split the card page, thread and conftest tests by page (plan)

## The lead, 2026-12-03 08:45

> Approved by the owner on 2026-12-03: approved plan/f342: queued f342-01-markup-own-module, f342-02-sheet-own-module, f342-03-card-page-own-module, f342-04-thread-proposals-own-module, f342-05-conftest-keeps-the-shared, f342-06-replan; F342 goes last on the board

## The runner, 2026-12-22 18:38

> f342-04-thread-proposals-own-module blocked: the lead ticket changed nothing.
> Its work is on task/f342-04-thread-proposals-own-module; its run's logs are in .softfield/var/runs/20261222-180921/f342-04-thread-proposals-own-module.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-22 18:41

> I've reworked the blocked ticket and added two more. The five waiting tickets pass the pre-flight check, apart from the blocked copy of f342-04, which goes when you approve.
>
> 1. **What went wrong: I gave the ticket a size it couldn't reach**: The ticket said test_thread.py must end at 1,700 lines or less. That was measured on 3 December, when the file had 2,527 lines. By today it had grown to 3,342, even after f342-02 took 502 out: the since-the-review plate, the memory suggestions on a point, the fast lane switch and the stars all came in between. The tests the ticket moves are only about 470 lines, so about 2,870 would be left. The job worked that out in 31 seconds, changed nothing and said why in its last message. It cost $0.30, and no work is lost.
>    Action: Bring the ticket back without the size limit (point 2).
> 2. **The fix: three moves instead of one**: Dropping the limit alone would unblock the ticket but leave a 2,870-line file, which is what this card is meant to end. So the thread page now splits into its messages (new ticket f342-07), its proposals (f342-04, reworked) and the since-the-review plate (new ticket f342-08). I expect test_thread.py to end at about 1,300 lines, and the three new test files at about 1,070, 480 and 510. Nothing changes on screen, and tests are only moved.
>    Action: Tickets f342-07, f342-04, f342-08, in that order; f342-05 and f342-06 follow.
> 3. **The ticket's list of what to move also had gaps**: The proposals code uses a few helpers and the message type, which the ticket didn't name. Left where they were, the two files would have had to import each other. The proposal page's own file also imports from the thread's, and the ticket didn't say so. The reworked tickets name all of these. If a job finds another gap, they tell it to put the code where imports still run one way and carry on, not stop.
>    Action: In the reworked tickets, and D3 in the card doc.
> 4. **Sizes are now a target, measured at the end**: Files keep growing between a plan and its build, so a move is done when what it names has moved. The last ticket, f342-06, measures every file against the target of 1,700 lines and writes down any that are over.
>    Action: D7 in the card doc.
> 5. **The cost: two more lead tickets**: The first three moves cost $0.67, $2.18 and $0.96. The two added ones are of the same kind, so I expect roughly $1 each.
>    Action: Nothing.
> 6. **The block message hid the reason**: The job explained exactly what was wrong and how to fix it, but your desk and this thread only said "the lead ticket changed nothing". The answer sat in a log file. F344, Prune each project's old Docker images and cap the build cache after a build, was blocked with the same words, and its reason was in the log too. The runner already has that last message when it blocks the ticket, so it could show it. It's a different theme from this card, so I'd give it its own.
>    Action: Text to plant: "When a lead ticket is blocked because it changed nothing, show the job's last message as the reason, on the desk, on the ticket's page and on the card's thread, instead of only 'the lead ticket changed nothing'."
>
> Proposals:
> - F342: bring back f342-04 without its size limit, and split the thread's tests in three (replan)
