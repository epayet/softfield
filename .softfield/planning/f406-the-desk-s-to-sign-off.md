# F406: Say on the desk's To sign off row when the lead replied since the review

The planning thread behind F406's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-19 08:53

> The desk's To sign off row could say "the lead replied since the review" when it did, from the same since-the-review data, so I know before opening the card. From F382's review.

## The lead, 2026-12-21 21:19

> I've drafted the plan for F406 on its plan branch: a mock-up, the card's doc and two developer tickets. The tickets pass the ticket check; the mock-up hasn't been opened in a browser.
>
> 1. **Today's row already says "the lead replied", but not since when**: When a card's thread ends on the lead's message, the To sign off row already reads "the lead replied 2 h ago · reviewed, waits for your sign-off". That comes from the thread's last message, not from the review. So it can't tell you whether the reply came after the review, or whether it changes the sign-off. Of the last 15 cards you signed off, one (F359, Edit a waiting idea) had a lead reply after its review. The other 14 had their last lead reply before it, on threads that were already closed, so the misleading case is rare. The real gain is the anchor to the review plus a short verdict.
>    Action: Plan f406: the row gets the review-based line and loses the last-message words (D3, D5).
> 2. **The row also says whether the sign-off still stands**: "The lead replied" alone still sends you into the card to see if it changed anything. So the line adds a short form of the sign-off line from the card's plate, built by the same rule: "an answer only; the review stands", "its replan waits for your approval", or "new drafts wait; the review stands". For a reply with no drafts, you know you can sign off without opening the card.
>    Action: D1: one rule gives both the plate's sentence and the desk's short form.
> 3. **One loader, so the desk and the card can't disagree**: The desk calls a new card_since_review in thread.py. It reads the same review time and the same since_review function as the card's plate (F382, Say at the top of a card waiting for sign-off what happened since its review). Nothing new is stored. A card with no review time keeps today's words. A row whose message waits for the lead stays dashed, "being revised", as today.
>    Action: D2, D3 in f406-01.
> 4. **Mock-up: a line of its own under the title**: It uses the real times of three cards: F180, The factory's memory (replied with a replan), F359, Edit a waiting idea (an answer only), and F394, Needs you back at the top (nothing since). Each reply shows as a striped "Since the review" tag, then "the lead replied" in the lead's colour, the time and the verdict. The row's words now say when the review ended. A card with nothing since shows no line.
>    Action: f406-02 builds it on /planning.
> 5. **Two developer tickets, F382's split**: 01: the data and the row's words, with tests (difficulty 3). 02: the line on the page and its styling (difficulty 2). Both are small, follow F382's code, and touch no protected file.
>    Action: Queue both at approval.
>
> Proposals:
> - F406: the lead's reply since the review, on the desk's To sign off row (plan)
> - F406 mock-up: the desk's To sign off rows say when the lead replied since the review (mockup)
