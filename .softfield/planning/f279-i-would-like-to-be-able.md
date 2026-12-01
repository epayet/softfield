# F279: The queue: the whole factory's line on one page, in the runner's order

The planning thread behind F279's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-19 19:04

> I would like to be able to see the queue across the whole factory. in planning atm it's per per project, which makes sense. overview only shows the next few things, which is probably fine. is that worth a new page? want to see every ticket from which project, or things like checkpoints setup, etc. and it should be recomputed each begining of new task, ie out of tokens so just dev tickets go next etc, the dry run should probably help. there should be a sentence to explain current state, like over pace or fast lane or things like that. in fact it should be a cool factory view, maybe part of the new overview map we wanted to do or is that too much? new page sounds overkill but could see the whole queue with details for each ticket

## The lead, 2026-11-19 20:49

> I've drafted a plan on `plan/f279`. It adds a new page, The queue, showing every project's jobs and tickets in the order the runner takes them, with one sentence at the top saying what sets that order. The mock-up uses the real queue from 20:40, and all five tickets pass the ticket check.
>
> 1. **Is it worth a new page? Yes, and it isn't overkill**: At 20:40 the queue held 145 tickets and 2 jobs across 4 projects: softfield's 141 tickets, travel-companion's 3, coucou's 1 and wardrobe-teller's setup job. None of today's pages can show that list. The Overview has room for a few rows, and on a phone 145 would bury Now. The board shows cards rather than tickets, one project at a time. Tickets is also one project at a time, with the latest work first. A page on its own is cheap: one route and one template. I'd leave it out of the tabs (the menu is already being cut down in F194, The menu: Overview, Planning, Board in fixed places). You reach it from the Overview's Queue panel and from the map.
>    Action: f279-03 builds `/queue` from the mock-up.
> 2. **Part of the map? Linked from it, not inside it**: The map in F199 (The factory floor: a small strip on the Overview and a one-screen map) is meant to fit on one screen with few words; F199 D5 moved the words onto taps. A list of 145 rows would break that. What the map gets is a link: tapping its queue station gives the count and "The whole queue ›". The new page is drawn in the factory theme, with a belt of the next six crates at the top, so it still looks like part of the floor.
>    Action: f279-05, once F199's taps (f199-04) are built.
> 3. **Worked out at each pick, by the runner itself**: You're right that the dry run is the key. Today there are two orders: the runner picks with `choose_ticket`, while the dashboard rebuilds the order on its own (`queries.run_order`) and ignores Claude's limits. So the Overview can say something the runner won't do: that's set-aside bug-42, and bug-21 is the dry run getting jobs held by Claude wrong. In the plan, the runner works out the whole factory's list at each pick and stores it. The page, the Overview and `softfield run --dry-run` all show that stored list, so they can't disagree. The cost: during a long lead job (up to 2.5 h this week) the list is the one from the start of that job. That's still what the runner acts on next. Anything you approve or reorder meanwhile shows on the page as on its way, applied at the next pick.
>    Action: f279-01 (the lead's: the runner's code is protected) takes in bug-21. bug-42 has nothing left to fix once f279-04 lands, so I'll remove both then.
> 4. **The sentence that explains the order**: The runner writes it, using exactly what it uses to pick. The first rule that applies wins: you paused the factory; main fails its tests; Claude is at its limit until a given time (developers only); over pace or past a mark (developers first, the lead when nothing else can); the fast lane goes first; otherwise your board's order. Up to three facts follow. Tonight's version: "Over pace: developers first, the lead when nothing else can. Claude's week 82% used, today's pace 42%. 2 developer tickets can go now, about 35 min."
>    Action: Decision D4, built in f279-01.
> 5. **Found while checking: over pace is decided one project at a time**: The runner asks each project for a ticket in turn. If a project has nothing for developers, its first lead ticket fills the gap, even when another project has a developer ticket that can start. So once travel-companion's m8-08-trip-by-hand is done, its lead ticket m5-01-remove-memory-place-row goes before softfield's developer ticket f269-01. That spends Claude while over pace, which goes against ADR 50 item 2 ("when nothing else can start"). I read this from the code (`project_round`, `choose_ticket`). I couldn't watch it happen from here. Fixing it keeps an accepted ADR rather than changing a rule, so it doesn't need a new ADR. If you'd rather your project order beat the pace, say so and I'll drop the ticket.
>    Action: f279-02 (the lead's, tests first): over pace, a lead ticket fills the gap only when no project has anything else that can start.
> 6. **The Overview keeps its short list, from the same source**: I agree the Overview should keep showing just the next few. It reads them from the stored list, with the sentence under the count and "The whole queue ›" at the bottom. This waits for F132 (One view of the whole factory), whose f132-02 rebuilds that panel for every project first.
>    Action: f279-04, after f132-02 and f279-03.
> 7. **The mock-up to check**: One file with a Today / Proposed switch on a phone; on a wide screen the two sit side by side. Today is the Overview's Queue panel as it read at 20:40. Proposed has three pictures: the new page on a phone (one row opened to show a ticket's details), the Overview's panel after this card, and the page on a wide screen, with jobs and "Can go" on the left and the waiting groups on the right. The values are real; the "on its way" plate is an example, because nothing was waiting at 20:40.
>    Action: Open `.softfield/cards/f279-mockup/queue.html`, then approve or tell me what to change.
> 8. **Who builds it, and when**: Two lead tickets (f279-01 and f279-02, both in the runner's protected code) and three for developers (the page, the Overview's panel, the map's link). Once approved, the card goes to the bottom of the board, at #74. f279-04 waits for F132 and f279-05 for F199 whatever you do. If you want the page soon, drag F279 up the board: f279-01 and f279-03 need nothing else.
>    Action: Nothing, unless you want it moved up the board.
> 9. **Left out: a start time on each row**: "Starts about 21:15" on every row is tempting, but multiplying 17 minutes by a row's place is wrong as soon as the lead fills a gap or a job slips in. The page gives the developers' time, which can be counted: 2 tickets, about 35 min.
>    Action: Nothing; a card of its own later if you want start times.
>
> Proposals:
> - The queue: Today and Proposed, phone and wide screen (mockup)
> - F279: the plan and five tickets (plan)

## The lead, 2026-11-20 22:55

> Approved by the owner on 2026-11-20: approved plan/f279: queued f279-01-the-runners-plan, f279-02-gap-fill-across-projects, f279-03-the-queue-page, f279-04-next-in-line-from-the-plan, f279-05-map-opens-the-queue; F279 goes last on the board

## The owner, 2026-11-27 07:37

> 'jobs go before any ticket' is that true when claude is out?
> the copilot prereviews are new and not showing as next jobs.
> next on the belt has some weird line at the bottom. what is clicking on the belts supposed to do? i odn't get it
> i opened one of the mini tabs, claude is waiting for and then closed and it keeps reopening itself and scrolling at random places every now and then

## The lead, 2026-11-30 21:10

> I've checked the page, the code and the database against each of your four notes. Each problem has a fix ticket, and there's a small mock-up of the changed page. Nothing is queued until you approve.
>
> 1. **"Jobs go before any ticket" when Claude is out? No: the page said the opposite of what happens**: When Claude is at its real limit (100%, or resting after a refusal), its planning, review and direction jobs wait for the reset, and developer tickets go first. That's how it was on 27 Nov when you asked: the week was out until Mon 16:00. The page still showed those jobs under "Jobs go before any ticket". It also gets the opposite case wrong. Today at 17:06 the 5-hour window was at 79%. All ten jobs said "would park or go to a stand-in … over its cap of 75%", and "Next" named a wardrobe-teller lead ticket. Meanwhile the planner job on F279 was running at that very reading. ADR 50 removed that 75% hold: only the real limit stops Claude's jobs. The fix: a Claude job shows a wait only at the real limit. Then it moves to the Waits column as "waits for Claude's reset, <when>", so the Jobs heading stays true.
>    Action: f279-12 (the lead's: the runner's code is protected).
> 2. **The sentence and its first fact disagreed**: At 17:06 it said "Over pace", and its first fact was "Claude's week 5% used, today's pace 10%": the week was under its pace. What set the order was the 5-hour window, at 79%, past its 75% mark. The sentence will name the window that sets the order ("Past Claude's 5-hour mark: developers first, the lead when nothing else can"), and the first fact will read that window.
>    Action: In f279-12.
> 3. **Copilot's pre-reviews don't show as jobs**: Right. The page only mentions a pre-review in the "Next:" line, and only when nothing else can go; it's never a row. While Claude is out, each card Copilot would pre-review will be a row under Jobs: "Copilot reads it while Claude is out · goes when nothing else can start". One more thing you should know: no pre-review has ever run (the jobs table has none). That's what you reported on F315, Copilot's pre-review never starts under softfield run. The lead answered there today with the cause and a one-ticket plan. I'm keeping the two cards apart: F315 makes the runner start the pre-review, and this ticket makes the page show it.
>    Action: f279-13 (the lead's). The runner side is F315's plan, waiting for your Approve on F315's thread.
> 4. **The belt: what it was for, and why I'd remove it**: The six crates are rows 1 to 6 with no words. Tapping one jumps to its row, a few lines further down. The "weird line" is the belt's bed with roller ticks under the crates, which reads as a stray rule. I'd rather remove it than redraw it: it says nothing the rows don't, and the map in F199 (The factory floor: a small strip on the Overview and a one-screen map) is the factory's picture, linked from here. The alternative is to keep it with words on each crate and two machines (Claude, local developer) taking them. That's bolder, but it's a second list on a page that's already a list.
>    Action: f279-15 removes the drawing, its key, `BELT` and its CSS. If you want the labelled version instead, say so and I'll redraw it.
> 5. **The fold that kept reopening and the page jumping: a bug**: Every 30 s the page notes which folds are open, so it can reopen them after its refresh. But it reopened them after every refresh on the page, including the top bar's, which runs every 5 s. So a fold you closed after the last 30 s refresh opened again every 5 s, and each reopening pushed the page down. The fix keeps the folds exactly as you leave them and restores them only after the page's own refresh.
>    Action: f279-14 (developer, small).
> 6. **The mock-up**: Today is the live page at 17:06. Proposed shows the same moment without the belt, with the jobs going first and the sentence naming the 5-hour mark. A second picture shows 27 Nov, Claude's week out: Copilot's pre-review of F300 as a job, and Claude's three held jobs folded under Waits, "waits for Claude's reset, Mon 16:00". The fold fix has nothing to draw.
>    Action: Open `.softfield/cards/f279-mockup/queue-fixes.html`, then approve or tell me what to change.
>
> Proposals:
> - The queue after your notes: Today and Proposed (mockup)
> - F279: four fixes after your notes (plan)

## The owner, 2026-12-01 16:18

> I sent back your proposal “F279: four fixes after your notes” (f279-fixes).
>
> add a queue link from the menu too

## The lead, 2026-12-01 17:43

> I've added the Queue link to the menu as a fifth ticket, with the menu drawn into the mock-up. The other four fixes are unchanged, and all five tickets pass the ticket check.
>
> 1. **Queue goes in the menu**: I agree: the queue is a page you'll check on its own, not just from the Overview. I've put it first in More on the phone, ahead of Projects, since you'll use it more than Runs or Bench. On a wide screen it's the first page after Board's seam. This drops the first plan's "not a tab" decision, hence the flag. The hidden cost: the menu is laid out for exactly seven pages (F281, the menu fits the window). Each page has a fixed width and its own screen-width step, so an eighth means working all of them out again. Without that, the row would wrap on some widths. The ticket gives the new steps: all eight fit from about 1150 px, up from 1070. If you'd rather put it last, after Bench, the cost is the same, so I'd keep it first.
>    Action: f279-16 (developer): the link, and the menu's widths and steps redone for eight pages.
> 2. **The mock-up now shows the menu**: Below the page pictures, Today shows the More panel as it is now, with seven pages. Proposed shows it with Queue first, outlined, and the line "every project's jobs and tickets, in the order the runner takes them".
>    Action: Open `.softfield/cards/f279-mockup/queue-fixes.html`, then approve both proposals.
>
> Proposals:
> - The queue after your notes, and Queue in the menu: Today and Proposed (mockup)
> - F279: five fixes after your notes (plan)
