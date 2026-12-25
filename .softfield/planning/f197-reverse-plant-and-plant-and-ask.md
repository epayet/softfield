# F197: Plant and ask the lead comes first and yellow; Plant turns plain

The planning thread behind F197's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-02 17:43

> Reverse plant and 'plant and ask the lead '. Plant without asking should be secondary option not yellow

## The lead, 2026-11-02 23:08

> I drafted the swap for the Plant box and for F164's idea plate, with a mock-up and two small developer tickets. Nothing is queued until you approve.
>
> 1. **Swap the two buttons**: Agreed. Plant and ask the lead goes first in yellow, and Plant goes second as the plain button. The line beside them says them in the new order. It fits your habit: of the 180 plants that had the choice, 113 asked the lead.
>    Action: Ticket f197-01, for a developer: it's small and copies what's already there.
> 2. **The cost of the yellow button**: The easy press now spends Claude. The last six first replies on new cards (F190, F192 to F196, A blocked ticket doesn't link back through F58 is in progress) cost $0.53 to $4.01, most of them under $2, and each joins the line of replies. If you press yellow out of habit on the 67 or so notes you'd have kept quiet, that's roughly $100 a month at October's rate. I'd still do it: a question left unanswered costs you more, and Plant stays one tap away.
>    Action: Nothing. Reading how often you press each button at the card's review would show if the habit changes.
> 3. **F164, Plant a review's ideas straight from the review**: This card is about to add the same two buttons to each idea plate, drawn the old way, and the weekly report's ideas will reuse that plate. Left alone, Plant would be yellow there and you'd have this note again. I can't change F164's tickets from this card, so a second F197 ticket swaps the plate once F164's is built. F164 sits ahead of F197 on the board, so the order holds unless you drag F197 past it; then its second ticket waits for F164.
>    Action: Ticket f197-02, waiting for f164-03-idea-plates-with-plant.
> 4. **Mock-up**: Today and Proposed show the Plant box and the idea plate side by side, or one at a time with a switch on a phone. Each change has a dashed green outline.
>    Action: Approve it with the plan.
>
> Proposals:
> - Plant and ask the lead first and yellow, Plant plain (mockup)
> - F197: Plant and ask the lead comes first and yellow (plan)

## The lead, 2026-11-05 11:03

> Approved by the owner on 2026-11-05: approved plan/f197: queued f197-01-plant-box-asks-first, f197-02-idea-plate-asks-first

## The runner, 2026-12-25 01:22

> f197-04-fix-plant-box-asks-first-tests blocked: the lead ticket changed nothing.
> Its work is on task/f197-04-fix-plant-box-asks-first-tests; its run's logs are in .softfield/var/runs/20261225-011455/f197-04-fix-plant-box-asks-first-tests.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-25 01:24

> I drafted a replan that sets this ticket aside. I also updated the card's Done when for the Plant box as it is today.
>
> 1. **What went wrong: the ticket was out of date**: A checkpoint wrote it on 6 November, to tighten the tests of the two buttons, Plant and ask the lead and Plant, and of the line beside them. On 16 December F380, which added the Fast lane switch, replaced both buttons and that line with the choice Ask the lead / Build / Just plant and one send button. The job found nothing left to fix as written, said so and stopped. It took 36 seconds and cost $0.27, and there is no work on its branch to save.
>    Action: Nothing to do.
> 2. **The fix: set the ticket aside**: The part that mattered is already tested: a test presses send for each choice and checks whether the lead is asked. What's left is wording: the tests check how each line under the button starts, not the whole sentence. I wouldn't build that, because such a test catches little and has to change each time a line is reworded. The ticket now describes only that gap, in case a wrong line ever reaches the page.
>    Action: f197-04 moves from blocked to set aside.
> 3. **The card's Done when now describes today's box**: It still asked for two buttons side by side, so the review would have looked for something that is gone. It now says that Ask the lead is chosen when the box opens, with a yellow button, and that Just plant comes last, with an outlined button. What you asked for still holds there and on a review's ideas, and tests check both. With this ticket set aside, nothing is left to build and the card is due its review.
>    Action: Done when and How to test are reworded in the card's doc.
> 4. **Tickets going out of date is becoming a pattern**: This is the third in four days. A ticket of F342, Split the card page, thread and conftest tests by page, was blocked on 22 December because its file had grown past the ticket's size limit. One of F301, The what it's about section, was blocked on 24 December because its rule had moved to another file. Each failed run is cheap, but each one also needs a reply from me and an approval from you. F25, Whenever I plant something, does it check the current state, decided against checking each ticket when it is picked, until a stale one really happened. I still wouldn't pay for a Claude check on every ticket. The cheaper place is the plan that removes or moves something: it can search the waiting tickets for that name.
>    Action: If you agree, paste this in the Plant box: "When a plan removes, renames or moves something a page or a test uses, the lead searches the waiting tickets of every card for its name, and the ticket that makes the change also updates or sets aside the ones it breaks, as F342's D5 did. Three tickets were blocked for this from 22 to 25 December 2026: f342-04, f301-02, f197-04."
>
> Proposals:
> - F197: set aside the test ticket F380 made out of date (replan)
