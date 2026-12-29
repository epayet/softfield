# F440: Say it once on every page, and give the plain table pages the factory look

The planning thread behind F440's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 10:43

> Let's find opportunities to reduce noise on pages and get somerhing cleaner. Let's make pages more endfieldy too. Let's do a sweep of current pages. For every page highlight things that could be reduced or removed. And what could be cooler

## The lead, 2026-12-26 10:54

> I read every page live and turned the sweep into a plan of 15 tickets with a Today / Proposed mock-up.
> Two questions need your pick: how bold the page titles go, and what happens to Bench.
>
> 1. **What the sweep found**: There are two kinds of noise. The busy pages (Overview, Planning, Board) repeat themselves: 26 desk rows say "waits for your sign-off" under a heading that already says it. The table pages (Jobs, Runs, Agents, Tickets, Milestones, a project) print raw data: times to the microsecond, card names in long capitals, and 1,980 of 3,317 runs that had no job. The page-by-page table is in the card's doc.
>    Action: Approve the plan, or say which pages to drop.
> 2. **What gets cooler**: The boldest changes go where the look is weakest, on the table pages. Each opens with a striped page plate carrying its real counts. Each agent at work gets a machine plate. A job's checks become a line of stations that stops where it failed. Overview, Planning and Board mostly get lighter, because what runs or waits for you should stay first there.
>    Action: Look at the mock-up. Its "Calmer page plate" button shows the quieter version.
> 3. **Two wrong things I found on the way**: Agents shows wrong per-merge numbers for Claude: Opus reads "0.0 minutes" and Sonnet "0.2 attempts" a merge, because developer work is divided by all merges, lead tickets included. A run's page can also open another project's run: 574 run names are shared between projects, and the page looks up the name alone.
>    Action: Both are fixed in this plan, in the Agents and Runs tickets.
> 4. **Pages I would leave alone**: The floor is already the boldest page, and Reports is close behind. Projects waits for F422, Run and Stop on the Projects page no longer make the page jump. A card's page and its thread wait for F261, A short review on the card's thread, with the whole review one tap away. The board's 44 set-aside bugs are the biggest noise left there, and F231, Triage the set-aside bugs, and a Remove button for the ones not worth a run, deals with them.
>    Action: Nothing to do. To clear the board sooner, F231 is the card to keep near the top; it is #2 in Planted now.
> 5. **The mock-up hasn't been opened in a browser**: I can't open one from here, so its layout is unchecked. It covers 14 addresses and the top bar, using figures from today's pages. Two agents' plates are left out and named in a note.
>    Action: If something looks broken in it, tell me here and I'll fix the mock-up first.
>
> Proposals:
> - Every changed page, today and proposed (mockup)
> - 15 tickets: less noise on every page, and the factory look on the table pages (plan)

## The owner, 2026-12-26 11:17

> Agent allowance still shows today's pace. Board tickets I still want to see 0 out of 2 tickets with the progress bar. Else looks good

## The lead, 2026-12-26 12:01

> Both changes are in the plan and the mock-up. The pace change is its own small ticket, so the plan now has 16.
>
> 1. **Today's pace is no longer written**: You're right: I had removed it from the line, but the Room to spare plate still said "18 points under today's pace". I took your message as asking for both to go, so both do, on the Overview and in Planning's lead's window, and for Copilot's month too. The dashed post on the bar still marks today's pace. The mock-up left that bar out, so I've drawn it in. The cost: on a phone you no longer get the exact number, only where the post stands.
>    Action: A new small ticket does this on both pages. If you meant you want the pace kept in words, tell me here and I'll drop it.
> 2. **Over the pace, the plate keeps its number**: When Claude's week goes over its pace, the yellow Over pace plate still says "today's pace 42%". There it explains why developers go before lead tickets, so I would keep it.
>    Action: Nothing to do if you agree. Otherwise say so and the number goes there too.
> 3. **Board cards keep "0 of 2 tickets" and the bar**: A card with nothing done yet keeps its empty bar and its count, exactly as today. The board ticket and the mock-up both say so now.
>    Action: The board ticket is corrected.
> 4. **Your two open choices are settled**: I read "else looks good" as a yes to both of my picks: the bold page titles with the hazard stripe, and Bench off the menu with a link from Agents.
>    Action: Written down in the card's doc. Say so here if you wanted another option for either.
>
> Proposals:
> - Every changed page, today and proposed (mockup)
> - 16 tickets: less noise on every page, and the factory look on the table pages (plan)

## The lead, 2026-12-26 12:05

> Approved by the owner on 2026-12-26: approved plan/f440: queued f440-01-short-times, f440-02-page-plate-on-runs, f440-03-jobs-list, f440-04-job-page, f440-05-agents-numbers, f440-06-agent-machine-plates, f440-07-tickets-list-first, f440-08-milestones-short-keys, f440-09-project-page-plates, f440-10-desk-says-it-once, f440-11-archived-latest-twenty, f440-12-board-says-it-once, f440-13-overview-one-line-each, f440-14-queue-history-memory, f440-15-bench-off-the-menu, f440-16-pace-is-drawn-not-written; F440 goes last on the board

## The lead, 2026-12-27 09:01

> Merged F460 here: The owner asked for two texts to go, as noise.
> 1. On a proposal's review page: the sentence "Information first, then what needs a look, then your choices…" and the key of grey, yellow and orange edges, because each card already says what it is. Both are in factory_dashboard/templates/proposal.html (the `lede` and `kinds-key` lines under `kinded`); each point carries its own tag and each group its own heading. tests/factory_dashboard/test_proposal.py checks the key's words. No F440 ticket covers this page.
> 2. On Memory: "This file is yours: press Edit, or change it in any editor… The next job reads it as it is." The waiting ticket f440-14-queue-history-memory only cuts it to once per part; the owner now calls it noise altogether. tests/factory_dashboard/test_memory.py uses that line to check which files are whose.
> Still open: the change to F440's plan for both.

## The owner, 2026-12-27 09:01

> From F460, merged here:
> On the reduce noise theme this is not necessary as each cars is clear on what it is: "Information first, then what needs a look, then your choices. Everything counts as agreed unless you comment or pick another option.
>
> grey edge: for your information
> yellow edge: needs a look
> orange edge: your choice" -- this is noise too: "This file is yours: press Edit, or change it in any editor (~/.config/softfield/owner.md). The next job reads it as it is."

## The lead, 2026-12-27 09:08

> You're right on both lines, so both go. The change is one small new ticket and an edit to the waiting Memory ticket.
>
> 1. **The review page loses its intro and its colour key**: Each point already carries its own tag, such as "Needs a look", so the sentence and the three edge colours only repeat it. The coloured edges, the tags and the group headings stay. Older proposals open with a similar sentence ("Every key point, in plain words…"), and I'd remove that too. My first sweep missed this page.
>    Action: A small new developer ticket removes them.
> 2. **Memory loses "This file is yours" altogether**: The plan only cut it to once per part. Now it goes completely: the file's path, the word "yours" and the Edit button already say it, and the page's intro says you can edit by hand. "Saved on softfield's main" stays, once instead of under each file, because nothing else there says where a change goes.
>    Action: The waiting ticket for Queue, History and Memory is corrected.
> 3. **On a phone, "counts as agreed" is no longer written**: On a computer, the Your review panel still says "Every point is agreed unless you comment on it". A phone hides that line to keep the buttons in one row, so there the rule would be written nowhere. I think that's fine, since you know it.
>    Action: Nothing to do if you agree. Otherwise say so and I'll keep a short line on the phone.
> 4. **"What happens next" is the other candidate on that page**: That panel shows much the same general steps on every review. I left it because it is where a change to queued tickets says it applies at once, even while paused, and F112, Plain words for "replan", is about to reword it.
>    Action: Leave it for now. If you see it as noise too, say so here and I'll plan its removal after F112, Plain words for "replan", keeping that one line.
> 5. **One waiting ticket changes**: The Memory ticket is already queued with its old text. It can't start before the page title ticket is merged, and this card is near the end of the board, so it is unlikely to start before you answer.
>    Action: Nothing to do, unless you move this card up the board first. In that case, set the Memory ticket aside until you've approved.
>
> Proposals:
> - Two more explanations go: the review page's intro and key, and Memory's "This file is yours" (replan)
> - Mock-up: the review page added, Memory corrected (mockup)

## The lead, 2026-12-27 09:49

> Approved by the owner on 2026-12-27: approved plan/f440: queued f440-18-review-page-no-key; changed f440-14-queue-history-memory

## The runner, 2026-12-29 07:27

> f440-28-fix-overview-one-line-each-tests blocked: tests/factory_dashboard/test_overview.py: 4038 lines, over the limit of 4000; it needs a planned split.
> Its work is on task/f440-28-fix-overview-one-line-each-tests; its run's logs are in .softfield/var/runs/20261229-063732/f440-28-fix-overview-one-line-each-tests.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-29 07:30

> The ticket's work was fine: its test file went 38 lines over the size limit. The fix is one move-only ticket first, then this ticket reworked, because I also found that the goal line it was testing is drawn in the wrong place.
>
> 1. **Why it blocked: a test file reached its size limit**: The Overview's test file may hold 4,000 lines. The ticket that ran just before added 389 and left it at 3,962. This one added 76 more, which made 4,038. The attempt stopped at the size check, so its tests never ran in the checks.
>    Action: A new lead ticket goes first and only moves tests: about 930 lines on Next in line go to the test file of the Overview's page, which has 132 today. The Overview's file drops to about 3,030, so other cards' waiting tickets have room there too.
> 2. **The goal line in Next in line starts in the wrong place**: In the mock-up you approved, a ticket's goal starts under its name. On the page it starts further left, under the row's number. The ticket that was meant to fix this merged anyway, because its tests never measured where the goal starts, and the one on equal row heights never opened a browser. I read this in the style sheet; I haven't seen it drawn.
>    Action: The blocked ticket comes back under the same name, now with the style fix as well as the tests. It rewrites the four weak tests to measure the drawn page on a phone and on a computer. It starts again from main and doesn't reuse the blocked attempt.
>
> Proposals:
> - Move Next in line's tests, then put the goal under its ticket's name (replan)
