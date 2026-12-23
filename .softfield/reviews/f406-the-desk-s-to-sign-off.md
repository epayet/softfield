# Review: F406, Say on the desk's To sign off row when the lead replied since the review

- **Status:** round 1 done, every finding fixed by the review; waits for your sign-off.

## Sign-off sheet

### 1. What changed
- A card under To sign off now says on a line of its own when the lead replied since its review, and whether your sign-off still stands: "an answer only; the review stands", or "its plan waits for your approval".
- The line under it says when the review ended. A reply from before the review no longer reads as a new one.
- The Since the review plate on the card's own page also changed. A new plan waiting for you now comes before an older one you approved, and an approved plan says its tickets are built, so try them first.
- The after pictures can't show the line: Softfield had no card to sign off when they were taken. The first build differed from the mock-up (the tag's words sat on the hazard stripes); the review put the mock-up's own styling in.

### 2. How to test it yourself
1. On your phone, open Planning for travel-companion. Under To sign off is the map card, M17.
2. If you haven't answered its latest reply yet, its row says "Since the review", "the lead replied … ago · its plan waits for your approval", then "reviewed … ago" with all its key points.
3. Open the card: the Sign-off line of its Since the review plate says the same, in a full sentence.
4. Send a message on it and go back to Planning: the row turns dashed, "being revised", and the Since the review line is gone.

### 3. Done when, as of now
- **Met:** a lead reply after the review shows on the row. The live page already drew M17's line, but with the wrong words; the review's fix is checked by a test built like M17, not yet on the live page.
- **Met:** with nothing since the review, or only older replies, the row says "reviewed N ago · waits for your sign-off" and has no such line (tests).
- **Met:** a row whose message waits for the lead stays dashed, "being revised", with no such line (tests).
- **Your check:** how the line looks on your phone, in the dark and the light theme. The review tested that it fits 390 px and that the tag is clear of the stripes, but has no picture of it.

### 5. Decisions made along the way
- **A plan approved since the review reads "approved and built: try it first".** The plan's words were "new tickets come first", but a card only comes back to To sign off once those tickets are done, so that was never true there. *The review.*
- **A newer plan waiting for you comes before one you already approved.** The planned order was the other way round, and hid M17's open plan. *The review.*
- **The runner's "Approved by the owner on…" note isn't counted as a reply on the desk.** It is stored as the lead's, so the row would have dated the lead's reply by your own press. The card's page still lists it. *The review.*

### 6. What next
- **Factory:** the bug showed only on travel-companion's page, and the pictures were of an empty desk. The second line on the clean-ups card F417 (`since_review`'s early return) is already done here, so it can come off that card.
  > When a review reads a changed dashboard page, and when its after pictures are taken, use whichever project has the case the card added, not only Softfield: F406's pictures showed a desk with nothing to sign off while travel-companion had the very row, with the wrong words on it.
  > On a To sign off card's Since the review plate, list the tickets built since the review, each with its one-line goal and a link, so I know what to try before I sign off.

### 8. How the work went
- The checkpoint's five findings were all right, and the fix ticket after it mended the main one only halfway: it cut the lost words back out of the row's text instead of moving the step to where the plan put it.
- That ticket also left the message order alone: its Context named the fault, but no Done when line did.
  > When a ticket is written for a finding, have the ticket check refuse it unless each fault its Context names has a Done when line of its own; f406-03 left one out and it wasn't fixed (`runner/instructions/task-writing.md`).
- The tests were built by hand on tidy cards with one reply each. A real card had two plans, an approval note and seven tickets, and that is where the rule broke.

### 9. What clogged the factory line
- 80 minutes on f406-01's three failed local tries (17:37 to 18:17, then 18:36 to 19:16). The last two stopped after 20 minutes without an edit, and Sonnet then did it in 8 minutes for $0.54. It spanned two pages' modules, which the routing notes already give to the lead.

<!-- runner report -->
<!-- /runner report -->
