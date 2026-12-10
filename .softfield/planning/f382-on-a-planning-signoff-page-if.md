# F382: Say at the top of a card waiting for sign-off what happened since its review

The planning thread behind F382's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 10:18

> on a planning signoff page, if i don't sign off yet and i comment on something and the reply comes back, on a glance it's hard to know whether it has done something since the original signoff request. i have to scroll down to see if there's a reply to my previous question. sometimes if it replanned something, i can see it at the top, but if it still says approved i'm guessing this is a fresh signoff, but maybe i got a reply anyway so i scroll down to see. it's not super clear

## The lead, 2026-12-10 12:28

> I drafted a plan for this: one "Since the review" plate at the top of a card waiting for sign-off. There's a mock-up drawn on F180's real thread, and two developer tickets.
>
> 1. **Why you have to scroll today**: I checked on F180, The factory's memory: it was reviewed at 07:52, you wrote at 10:18, and the lead replied at 12:24. The page shows the card head, then your note, then the whole review with Sign off, and only then the conversation. On a phone the reply starts about three screens down. The steps strip at the top always shows the drafts of the last reply that had any, and it doesn't say when they came. So a reply with no drafts leaves the old plan reading "approved", and the page looks exactly like a fresh sign-off. That's the doubt you described.
>    Action: Nothing on its own: points 2 and 3 fix it.
> 2. **A "Since the review" plate under the card's title**: On a card that's reviewed but not signed off, a plate sits right under the title, above the steps. It shows each of your messages and each of the lead's replies since the review, with their times. A reply's new drafts show as links with their state. One Sign-off line says where you stand, in one of these ways: nothing since the review; your message waits for the lead; the review stands, it was an answer only; the replan is open, and approving it means its tickets get built before you sign off; or there are new drafts waiting for your approval. "Read the reply ↓" jumps straight to the reply. When nothing happened since the review, the plate is a single line saying so, which answers "is this a fresh sign-off?" without scrolling.
>    Action: Mock-up `.softfield/cards/f382-mockup/since-the-review.html` (F180's real values, plus the two other cases as examples). Built by f382-02.
> 3. **Why a plate, not moving the reply above the review**: Another option is to put the latest reply above the review whenever it's newer. I'm against it. The page would change order depending on the time, and you'd lose the habit of finding Sign off in the same place. It also still wouldn't say whether the reply changed anything. The plate only adds information at the top, and nothing else on the page moves.
>    Action: Choose: (a) the plate only (my recommendation); (b) also move the latest reply above the review when it's newer; (c) only move the reply, no plate.
> 4. **Alongside F261, A short review on the card's thread**: F261 (ready) shortens the review on the thread, so the reply moves up. That helps, but it doesn't say whether anything changed since the review, so this card isn't a repeat of it. The two touch different parts of the page (the card head here, the review section there), so neither waits for the other.
>    Action: None: both stay in the board's order.
> 5. **Two developer tickets, no new data stored**: The time the review ended already exists: the desk's "reviewed N ago" reads it from the latest review job. Ticket 01 moves that query into one function, so the desk and the thread both call it, and works out the plate's lines and its Sign-off line, with tests. Ticket 02 draws the plate in the factory theme, following the existing "Planted to build" plate in the same card head. Both pass the ticket check. Nothing new is stored, and nothing is removed: the steps strip stays, since it's the way to the drafts' pages.
>    Action: f382-01-since-the-review-data, then f382-02-since-the-review-plate, both developer, difficulty 3.
>
> Proposals:
> - Since the review plate on a card waiting for sign-off (mockup)
> - F382: what happened since the review, at the top of the card (plan)
