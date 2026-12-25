# Review: F65, review rounds until you sign off

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** reviewed (round 1): one blocking, four should-fix findings and two nits fixed by the review, one nit left as it is. Ready for sign-off.

### In short
Work you approve on a card you haven't signed off now gets its own review, and the card comes back opening on what changed since your comment.
It matches its plan, and its mock-ups closely, after this review fixed how the round is drawn.

### 1. What changed
- **A new review for each round.** More work approved and built on a reviewed card is reviewed again, from the last review on. Five cards have had theirs already: F38, F68, F204, F256 and F380.
- **The card's page opens on the round:** "Round 2: what changed since your comment", your messages quoted, then anything that needs your answer. The whole card, brought up to date, is in a fold below.
- **Approve takes the card off To sign off at once.** Its page says "More work approved" where Sign off was, with the round's step, its tickets and Drop this round.
- **A comment on a card in To sign off** dashes its one row, "being revised", until the lead replies, and reaches the lead as feedback on built work.

The after pictures show neither the round nor the plate: no card on `/planning` or `/planning/f65` was in that state. Read against the mock-ups instead, two things differ: your quotes have a yellow edge, not orange, and the plate doesn't number the round or say what each ticket does.

### 2. How to test it yourself
1. Open F69's thread in Planning: "More work approved" stands where Sign off was, with the day you approved it and three tickets ready.
2. On a card in To sign off, send a comment: its row turns dashed, "being revised". Once the lead replies, the row is solid and says so.
3. If the lead drafts more work, press Approve: the card leaves To sign off before the runner's next pick.
4. Press **Drop this round** there if you don't want it after all: its tickets are set aside, and the card is back with its earlier review.
5. Otherwise let it build: the card comes back opening on "Round 2: what changed since your comment".

### 3. Done when, as of now
- **Met:** Approve takes a card off To sign off at once, and its page says "More work approved" until the round is built and reviewed.
- **Met:** once built, a review reads everything of the card's merged since its last review, however many plans were approved.
- **Met:** a comment dashes the card's one row on the desk, and the row is solid again once the lead has replied.
- **Met:** a comment on a card waiting for sign-off reaches the lead as feedback on built work, with the current sheet. Tested; I found no real one to read yet.
- **Met:** Sign off works as before, at any round.
- **Your check:** the page opening on "Round N", with your messages quoted. The five cards above were reviewed before that part was built, so no real card shows it yet.
- **Your check:** Drop this round. It is tested, but nobody has pressed it on a real card.

### 5. Decisions made along the way
- **Your quotes have the yellow edge, not the mock-up's orange.** On this page yellow marks your words and orange the lead's. *The review.*
- **Drop this round goes once everything is merged and only the review is left.** There is nothing left to set aside, and the button promised otherwise. *The review.*
- **A round stuck on a blocked ticket keeps its plate and Drop.** The plan named only ready and running tickets, which left the page with neither the plate nor Sign off. *The review.*
- **A round that stops before its review is written isn't started again by itself.** It would have started again at every pick; it waits for more approved work. *The lead, on f65-01.*

### 6. What next
- **Factory:**
  - The same kind of slip happened twice here, once in each direction (see 8):
    > Have _to_html in factory_dashboard/markup.py return Markup, and drop the "| safe" after it in the templates, so a page can neither show the lead's tags as text nor print their raw Markdown unescaped.
  - An older repeat in a file this card touched:
    > Simpler: factory_dashboard/templates/thread.html and factory_dashboard/templates/milestone.html each draw the Sign off button, its "Signing off" shape and its status; share one partial, about 8 lines less.
  - Ideas that build on the rounds:
    > On the desk's To sign off, say "round 2 reviewed 3 h ago" on a card that came back from a round, so I can tell it from one I haven't seen yet.
    > On a card's whole review page, show "Round N: what changed since your comment" at the top too, as its thread does, so I don't have to go back to the thread to read it.

### 7. Left for later
- A reviewed card with only a review's own fixes left would also say "More work approved". No card is in that state today, so it isn't worth a run.

### 8. How the work went
- The checkpoint caught the round's text printed as raw Markdown. The follow-up fixed that, then showed "Needs your answer" with its HTML tags as text, and passed, because its test used one plain sentence.
  > Remember (engineering): Test a page that shows formatted text with a list, bold and code in it, and check exactly what the reader sees, because a plain sentence looks right even when the formatting is broken.
- The follow-up's styles were for names the page never used, so your messages still lost their line breaks. The tests now measure what the browser draws.
- The replan of 23 December was worth it: the first plan for f65-01 would have started no new review at all.

### 9. What clogged the factory line
- **f65-05 ran out of time twice on the local model,** about 2 h 30 in all; Sonnet then finished it in 9 minutes. It touched six files: a ticket that size is better split, or given to Claude from the start.

<!-- runner report -->
<!-- /runner report -->
