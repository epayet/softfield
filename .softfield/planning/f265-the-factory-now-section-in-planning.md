# F265: Planning's top tiles refresh by themselves

The planning thread behind F265's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-18 07:27

> The factory now section in planning doesn't seem to auto refresh ?

## The lead, 2026-11-18 07:28

> You're right that it doesn't refresh. I've drafted a small fix: one card doc and one developer ticket, which passes the ticket check. Nothing is queued until you approve.
>
> 1. **You're right: the two top tiles never refresh**: On Planning, only Coming and Your desk reload every 5 seconds. The two tiles above them, The factory now and The lead's window, are outside that reload. So what's running, the "Writing now … min in" line, the replies in line and both gauges stay as they were when you opened the page. F19 (Will I need to refresh planning) left the tiles out of its reload on purpose but never said why. F32 (The 5-hour lead's window says when it resets) noted it and accepted it at the time.
>    Action: Fix it in F265 with one small ticket (point 2).
> 2. **The tiles ride on the desk's reload, with no extra request**: Every 5 seconds the desk already fetches the whole Planning page and keeps only its own part. The same fetch can also update the two tiles, the way the Overview updates Now, Queue and the allowance from one request. Adding a third reload of its own would mean one more request every 5 seconds, which F19 set out to avoid.
>    Action: Ticket f265-01-tiles-refresh (developer, small): it follows the Overview's example in the code.
> 3. **The tiles pause while you type, like the desk**: The reload waits while you're typing in the Plant box or scrolling, so the tiles can be a few seconds late then. That's the trade the desk already makes: a few seconds late beats a wiped note.
>    Action: Nothing.
> 4. **No mock-up**: Nothing on the page moves or looks different. The tiles show what they were always meant to show, kept current, so I didn't draw a mock-up.
>    Action: Nothing, unless you want one.
>
> Proposals:
> - F265, Planning's top tiles refresh by themselves (plan)

## The owner, 2026-11-18 07:30

> It's the same for the answers wanted the orange dashes stay even though it's been approved or archived since. Same with the lead reply. The lead replied already but the box was still orange until I refresh. Be careful of not disturbing current typing with auto refreshes

## The lead, 2026-11-18 07:33

> I found why the orange dashes stay. The desk does reload every 5 seconds, but it holds off for 10 seconds after any scroll, and coming Back to Planning counts as a scroll. When the hold ends, nothing catches up. I've added a second ticket that fixes this and still leaves your typing alone. Both tickets pass the ticket check; nothing is queued until you approve.
>
> 1. **Your desk does reload, but your scrolling holds it back**: Your desk already reloads every 5 seconds, and a page reload showed the right state, so the page had stopped asking. It holds every reload for 10 seconds after any scroll. On a phone you scroll the desk all the time to read it. Coming Back from a plan or a thread also counts as a scroll. Each scroll restarts the 10 seconds, so a desk you keep reading never refreshes. When the hold ends, nothing catches up: the next try is the next 5-second tick, and a new scroll holds that one too. I can't prove from the code alone that this is what you hit, so the fix starts by reproducing your three cases in a browser: approve then go Back, a reply landing while you scroll, and an archive.
>    Action: Ticket f265-02-live-parts-catch-up (lead, tested first).
> 2. **The fix: a shorter scroll hold, and an immediate catch-up**: The hold after a scroll drops from 10 seconds to 2 after you stop. That's long enough not to move the page under your finger. When a hold ends, or you come Back to the page, it reloads at once instead of waiting for the next tick. This lives in one place shared by every live page (Overview, board, threads), so they all get the shorter scroll hold. The immediate catch-up is wired on Planning and on threads for now; other pages can follow.
>    Action: In f265-02, decisions D5 and D6 in the card doc.
> 3. **Your typing stays safe, as you asked**: The holds that protect what you type stay as they are. Nothing reloads while a box has the cursor, holds text you haven't sent, or sits in an open fold, or while text is selected. The ticket tests this directly: a half-typed note in the Plant box survives every reload and every catch-up.
>    Action: Covered in f265-02.
> 4. **The lead tickets run first in the queue**: At about 48 minutes a ticket, the dashed boxes keep happening until these land, and they sit behind the rest of the queue as things stand. If they bother you daily, move F265 up the board once it's approved: there are two tickets, a small one for a developer and one for the lead.
>    Action: Nothing, unless you move it up the board.
>
> Proposals:
> - F265, Planning's top tiles refresh by themselves (plan)

## The owner, 2026-11-18 08:34

> the board tickets also don't refresh on the board page, i had to refresh the page

## The lead, 2026-11-18 12:20

> The board has the same cause as Planning. I've added a third ticket so the board catches up too; all three tickets pass the ticket check.
>
> 1. **The board has the same cause as Planning**: The board already checks for changes every 10 seconds. That came with F209 (The board lights the card at work and keeps itself up to date). It skips a check while you drag a card, have moves you haven't sent, or have the ⋯ menu open. It also skips while the page is holding for scrolling or typing, and the board shares Planning's 10-second hold after any scroll. On a phone you scroll the board all the time, sideways through the stages too, so nearly every check falls inside a hold. When the hold ends, it waits for the next 10-second check, which you may scroll through again.
>    Action: Fixed by f265-02's shorter hold (2 seconds after you stop) plus ticket f265-03 below.
> 2. **The board's "refreshes every 10 s" line was wrong while it was held**: The small line on the board's plate keeps saying "refreshes every 10 s" while scrolling or typing holds the board. Only moves you haven't sent and a dashboard that doesn't answer change those words. So the board told you it was fresh when it wasn't. With the fix, it reads "Refresh held while you scroll or type" until a check goes through.
>    Action: In f265-03.
> 3. **No mock-up for the board line**: It's one more wording state for a line that already exists, in its existing "not fresh" style. Nothing moves and there's no new colour or shape, so I didn't draw a mock-up.
>    Action: Nothing, unless you want one.
> 4. **F265 now covers every live page, not just the Planning tiles**: The card started with Planning's two top tiles. It now also covers your desk, threads and the board, because they share one cause. That's still one theme (live pages that stop following), so it stays one card rather than a new one. Other live pages, such as the Overview, get the shorter scroll hold too. Their immediate catch-up can follow later if you notice the same thing there.
>    Action: Nothing.
>
> Proposals:
> - F265, Live pages keep up by themselves: Planning, threads and the board (plan)

## The lead, 2026-11-18 19:13

> Approved by the owner on 2026-11-18: approved plan/f265: queued f265-01-tiles-refresh, f265-02-live-parts-catch-up, f265-03-board-catches-up; F265 goes last on the board

## The lead, 2026-12-09 07:21

> Merged F375 here: When a reply finishes on planning I have to refresh the…

## The owner, 2026-12-09 07:21

> From F375, merged here:
> When a reply finishes on planning I have to refresh the page to see it

## The lead, 2026-12-09 07:22

> Your F375 note is the same problem as F265, and it isn't fixed yet: the fix ticket, f265-02-live-parts-catch-up, is still waiting in the queue. I've added your case to that ticket as a fourth browser test; the reworked ticket passes the ticket check.
>
> 1. **A finished reply needs a reload because the fix hasn't run yet**: An open thread does check for the lead's reply every 5 seconds. But it skips the check for 10 seconds after any scroll, and on a phone you scroll nearly all the time, so the check almost never runs. When you stop, it doesn't catch up straight away either. The fix is f265-02-live-parts-catch-up: the hold drops to 2 seconds, and the page catches up as soon as you stop scrolling or come back to it. It covers the thread as well as your desk, but it is still waiting in the queue, so the code still holds for 10 seconds today. Only f265-01, which keeps the two top tiles up to date, and two test fixes have landed.
>    Action: Fixed by f265-02 when it runs.
> 2. **Your case becomes a test in f265-02**: f265-02 already makes the thread catch up, but none of its tests checked the thread. I've added your case: a thread is open while its reply is being written, you scroll, the reply lands, and it must show without a reload within a few seconds of you stopping. The lead writes this test first, so it is shown to fail on today's code before the fix. The card's Done when gets the same line.
>    Action: Replan: f265-02 gets a fourth case and the thread's test file.
> 3. **Pause first if you want this exact version to run**: f265-02 is ready, and its dependency f265-01 is done, so the runner could start it before you approve. If it does, it runs without your new case. Pause the factory from the top bar before approving if that matters to you; approving lifts the pause.
>    Action: Pause, then approve the replan.
> 4. **F265 sits about 40 cards down the board**: F265 is about 40th of the ready cards, behind F180, How does one mould their taste, and most of the line. At about 22 minutes a ticket, that's many hours of work before it. You've hit this on Planning, threads and the board, so I recommend dragging F265 near the top. It has two ready tickets for the lead and one small developer ticket after them.
>    Action: Drag F265 up the board, if you agree.
>
> Proposals:
> - F265: a finished reply on an open thread is tested too (replan)

## The lead, 2026-12-09 09:04

> Approved by the owner on 2026-12-09: approved plan/f265: queued nothing; changed f265-02-live-parts-catch-up

## The lead, 2026-12-09 20:42

> Merged F379 here: the 'Logs · live every 5 s' don't seem to update very…

## The owner, 2026-12-09 20:42

> From F379, merged here:
> the 'Logs · live every 5 s' don't seem to update very well, it wasn't updating at all i had to refresh the page or go to all logs

## The lead, 2026-12-09 20:43

> The Logs box stops updating because it holds itself back: each time it jumps to the newest line, the page counts that as you scrolling and waits. I've added one small developer ticket to F265 for it; it passes the ticket check and waits for your approval.
>
> 1. **Why the Logs box stops updating**: The box under an app on the Projects page asks for new lines every 5 seconds, but only when the page thinks you're not busy. After each new batch, the box jumps to its last line. The page counts that jump as you scrolling and holds every live part for 10 seconds, the box included. So each update blocks the next ones, and any scroll of your own on the phone starts the 10 seconds again. All lines has its own Pause button instead of that check, which is why it kept up.
>    Action: Ticket f265-08-logs-box-keeps-up, below.
> 2. **The fix: the box updates whenever it's open, like All lines**: The box only shows lines, so a refresh can't lose anything you're typing. It will update every 5 seconds while it's open, unless you've selected text inside it. Its own jump to the bottom, and your scrolling inside it, will no longer hold the rest of the page. I recommend this over waiting for f265-02: the shorter 2-second hold there would still leave the box blocking itself after every update.
>    Action: In f265-08 (developer, after f265-02, which changes the same scroll code).
> 3. **Pause first if you want this exact version to run**: This replan adds a ready ticket to F265. Nothing runs it until f265-02 is done, and f265-02 hasn't started. Pausing isn't needed unless F265 is about to be picked; approving the replan lifts any pause you set.
>    Action: Approve the replan.
> 4. **F265 still sits about 40 cards down the board**: Three of your notes now land on this card: Planning, a reply on an open thread, and the Logs box. Its first fix, f265-02, is still waiting behind about 40 cards. Lately a ticket takes about 13 minutes, so moving F265 near the top would land all of these in about an hour of work.
>    Action: Drag F265 near the top of the board, if you agree.
>
> Proposals:
> - F265: an app's Logs box keeps up while it's open (replan)

## The lead, 2026-12-09 21:27

> Approved by the owner on 2026-12-09: approved plan/f265: queued f265-08-logs-box-keeps-up

## The lead, 2026-12-24 12:34

> Merged F430 here: The owner asked again (2026-12-24) for a reply to show on an open planning page without refreshing, after f265-02 had landed.
> Likely cause, from the code and its history, not yet reproduced in a browser: a regression in `window.nothingToLose` (`factory_dashboard/templates/base.html`), which `liveIdle` uses. The selection hold was `String(getSelection())`, true only with text really selected. f265-09 (19349cda) replaced it, and f265-10 (1139730f, 2026-12-16) made it `getSelection()?.rangeCount`, which is also 1 for the empty caret a plain click leaves. One click can then hold every part that waits on `liveIdle` (desk, threads, proposals, Overview, line, board, queue) and the reload for a new version.
> The tests hid it: f265-10 added `getSelection().removeAllRanges()` after clicks in test_coming.py (two), test_planning.py, test_proposal.py and the thread test now in test_thread_proposals.py.
> Still open, to plan on F265: hold only for a selection that isn't empty; the same `rangeCount` check in the Logs box trigger (`_partials/app_row.html`, pinned by test_projects.py); remove those five `removeAllRanges()` calls; add a browser test that clicks plain text on an open thread, lets a reply land and sees it within a poll, while really selected text still holds. f265-11 (ready, tests only) touches test_projects.py too, so order the two.

## The owner, 2026-12-24 12:34

> From F430, merged here:
> if i'm on a planning page and a reply got there, i expect to see it without refreshing

## The lead, 2026-12-24 12:36

> I've traced the missing refresh to a change made on 16 December, and I'm handing you a one-ticket fix that passes the ticket check.
>
> 1. **You're right, and it's most likely our own regression**: An open thread looks for the lead's reply every 5 seconds, but waits while text is selected so your selection isn't lost. A fix on 16 December made that check too broad: it also counts the invisible cursor left by a plain click, or by typing in a box and leaving it. After one click the page can stop updating until that cursor goes away. I found this by reading the code and haven't seen it happen in a browser, so the ticket starts by reproducing it. If the click turns out not to be the cause, the ticket looks for the real one before fixing anything.
>    Action: Ticket f265-12-a-click-holds-nothing (lead, tested first).
> 2. **The fix: only text you really selected holds the page**: A click no longer stops anything. Half-typed words, an open comment box and really selected text still hold the page, as you asked before. Your desk, the Overview, the board, the queue and the line use the same check, so they are fixed too. The Logs box on Projects has its own copy of the mistake; both will now use one shared rule.
>    Action: In f265-12.
> 3. **Why our tests missed it**: The 16 December change broke four existing tests' expectations, and five lines were added to them that clear the cursor by hand, which you never do. The ticket removes those lines and adds your case: click on a thread's text, let a reply land, and see it appear without a reload.
>    Action: In f265-12.
> 4. **The fix goes before F265's three leftover test tickets**: Three small tickets that only strengthen tests were still waiting on this card. They now run after the fix, so it isn't delayed and they don't lock in the faulty check. The line could still start one of them before you approve, but F265 isn't among the next 25 tickets, so that's unlikely. If you want to be sure, move the card down the board or set those tickets aside until you've approved.
>    Action: f265-06, f265-07 and f265-11 now wait for f265-12.
> 5. **I'd move F265 to the top of the board**: This is the second time you've reported a reply that doesn't show, and the fault can affect most live pages. F265, Planning's top tiles refresh by themselves, is about 30th on the board. The fix is one ticket, and tickets lately take about 6 minutes of work each, so putting it first costs the other cards little.
>    Action: Drag F265 to the top of the board, if you agree.
>
> Proposals:
> - A click no longer stops a page from refreshing (replan)
