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
