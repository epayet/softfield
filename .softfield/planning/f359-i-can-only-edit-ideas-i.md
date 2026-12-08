# F359: Edit a waiting idea or message as often as you like, not just once

The planning thread behind F359's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 15:43

> I can only edit ideas i've planted but the runner hasn't picked them up yet only once.

## The lead, 2026-12-07 20:45

> The runner already applies several edits in a row, and the last one wins. Only the pages stop you editing a second time, so the plan fixes the two pages and leaves the runner alone.
>
> 1. **Why you could edit only once**: This was a rule, not a bug. F14, Coming planted ideas clickable, decided that an idea with one edit on its way can't be changed again (its D5). The runner already takes any number of edits and applies the last one. It has a test for that. The block is only on the page: after one Save, the row in Coming seeds no longer opens. On 5 December you edited F355 at 15:17, then had to wait until the runner's pick at 15:43 to change it again.
>    Action: Pages only: the plan changes nothing in the runner.
> 2. **The fix: the row keeps opening**: After a Save, the row in Coming seeds still opens, holding your latest words, and Save sends another edit. The dashed orange edge stays while an edit is on its way. Cancelling stays final: a cancelled idea stays closed and struck through.
>    Action: Ticket f359-01-edit-a-plant-again (developer), built from the mock-up.
> 3. **Messages on a thread too**: A message waiting on a thread has the same one-edit lock, so I've included it as a second small ticket. Your note named only ideas: say if you'd rather leave messages as they are.
>    Action: Ticket f359-02-edit-a-message-again (developer).
> 4. **The mock-up**: edit-again.html shows Coming seeds as it was at 15:18 on 5 December, with your real F355 and F359 notes. Today: the edited row is closed. Proposed: the same row opens with your latest words, Save and Cancel it, and a hazard-yellow 'Tap to edit again' tab.
>    Action: Tone the tab down if it's too loud.
> 5. **Joint with F232, A plant waits 2 minutes before it becomes a card**: Both cards change the Coming seeds rows. F232 is ready and comes earlier on the board, so it is built first, and this card just sits on top of it. The two fit together: F232 gives you 2 minutes to edit when the factory is idle, and this card lets you edit as often as you like in that time. While a ticket runs, the wait until the next pick is still about half an hour.
>    Action: Nothing: the board order already puts F232 first.
>
> Proposals:
> - F359: edit a waiting idea or message again (plan)
> - F359 mock-up: edit a waiting idea as often as you like (mockup)

## The lead, 2026-12-07 23:28

> Approved by the owner on 2026-12-07: approved plan/f359: queued f359-01-edit-a-plant-again, f359-02-edit-a-message-again; F359 goes last on the board

## The owner, 2026-12-08 19:09

> the box keeps collapsing back when i click it, even with my cursor in it

## The lead, 2026-12-08 19:12

> I found why the box folds back and drafted one ticket to fix it. You approve it from this page. A few things to check are below.
>
> 1. **Why the box folds back**: Once an idea has an edit on its way, its row in Coming seeds has a status line inside it ('Asked: the runner will do it.'). That line checks with the runner every 5 seconds. The page has an older piece of code from F14, Coming planted ideas clickable, that redraws Coming seeds after any request sent from inside an idea's row. It was meant for Save and Cancel it, but it also fires on those 5-second checks. So every 5 seconds the row is redrawn folded, even with your cursor in it, and the words you had typed are lost. An idea with no edit on its way stays open, because it has no status line inside it. Messages on a thread don't have this problem: their status line sits outside the edit box.
>    Action: Fix it with the ticket in point 2.
> 2. **The fix: only Save or Cancel redraws the row**: The page will redraw Coming seeds only after you press Save or Cancel it, not after the 5-second checks. The status line keeps updating in place. A browser test will open an edited row, type in it, let 15 seconds pass, and check that the row is still open with the words still there.
>    Action: Ticket f359-07-edited-row-stays-open, done by the lead. The last ticket that changed this row (f359-05) failed three times with the developer and was finished by the lead.
> 3. **Move F359 up the board so it runs sooner**: F359, Edit a waiting idea or message as often as you like, sits near the end of the board, behind about 200 ready tickets. Its fix would run only after them. Until then, every time you edit an idea a second time you lose what you type after 5 seconds. Until it lands, write your edit somewhere else and paste it in, then press Save within 5 seconds.
>    Action: After you approve, drag F359 to the top of the board and press send. The fix is one short lead ticket.
> 4. **No new mock-up**: The fix makes the row behave the way the existing mock-up (edit-again.html) already shows it: open while you type. Nothing on screen looks different, so there's nothing new to draw.
>    Action: Nothing.
>
> Proposals:
> - F359: an edited idea's row stays open while you type (plan)
