# F391: The Top plate turns into Bottom near the top of a long page

The planning thread behind F391's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 23:27

> The backlog for softfield is getting long. Having the button that goes back to the top transform into go to the bottom instead when I'm an the top would help. Then goes back to go back to top

## The lead, 2026-12-14 20:08

> I've drafted the plan for this card: the floating Top plate also becomes a Bottom button, with one developer ticket and a mock-up you can check. Nothing is queued until you press Approve.
>
> 1. **One plate with two faces, not a second button**: On a page more than two screens long, near the top, the plate from F320 (A floating Top button, in the factory look, on every long page) says Bottom, with its arrows pointing down, and pressing it goes to the end of the page. Once you're more than one screen down it says Top again, as it does now. Between the two points (half a screen to one screen) it keeps whichever face it had, so it never flickers. On the board on a phone, with Planted pressed, that's one tap to #109 and one tap back to the stage buttons. On a short page like Projects it stays hidden at the top, as it is now.
>    Action: Ticket f391-01-top-plate-turns-into-bottom (developer, difficulty 2).
> 2. **It waits for F320's last ticket**: f320-02 is still in the queue. It rewrites the same short script in base.html, so the plate sits above the order bar and the Send box. Doing this one first would make the two clash, so f391-01 depends on it. Nothing else changes about where the plate sits.
>    Action: depends_on: f320-02-top-plate-follows-the-bottom-bars.
> 3. **The cost: the plate now covers a corner of the first screen**: Today the top of a page is clear. Now a 62 × 64 px plate will sit at the bottom right of the first screen on a long page, over the right edge of a card or two on a phone. It never covers the 'Working now' plate or the stage buttons, which are higher up. I think that's fine for one tap to the end. If it bothers you on the phone, the fix is to show Bottom only after your first scroll down.
>    Action: Nothing, unless you want the 'after the first scroll' version.
> 4. **Mock-up: Today and Proposed on the phone board**: Each picture shows the board with Planted pressed and real cards from today: the top of the page with the Bottom face, then the end (#105–#109) with Top. The plate grows from 56 to 62 px wide for both faces so the word Bottom fits. Nothing else about its look changes.
>    Action: .softfield/cards/f391-mockup/top-or-bottom.html
>
> Proposals:
> - The Top plate turns into Bottom near the top of a long page (plan)
> - F391 mock-up: the Top plate turns into Bottom at the top of a long page (mockup)
