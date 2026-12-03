# F321 review: Plant and build

- **Status:** done, signed off by the owner on 2026-12-03.

**Status:** reviewed, round 1: two should-fix findings fixed by the review, one nit left as it is. Waits for your sign-off.

### 1. What changed
- A third button, **Plant and build**, sits between "Plant and ask the lead" and "Plant", on the Plant box and on every review's idea. The lead plans the idea, then the runner approves the plan at its next pick: no desk item, one notification.
- The plan waits for you when it needs you: it drafts an ADR, asks a question, repeats a card, has no drafts, or its approval is refused. The desk item and the card's thread both end "held for you: <why>".
- The card's thread shows a striped "Planted to build" plate, with when it was approved and how many tickets were queued, in place of "Nothing becomes a ticket until you approve it".
- Matches the mock-up for the buttons, on a phone and a wide screen. The live database has no build plant yet, so the two thread plates were checked in the tests, not in the pictures.

### 2. How to test it yourself
1. On /planning on your phone, type "a test idea: the Planning page title says Planning room" and press **Plant and build**. The line under the buttons turns yellow and says it is on its way.
2. After the lead's reply and the runner's next pick, you get one notification, "A plan you planted to build was approved". Open it: the card's thread shows the "Planted to build" plate, and the card's tickets are last on the board. Nothing is on your desk.
3. Plant an idea that needs an ADR the same way. It waits on your desk, and both the item and the thread say "held for you: it drafts ADR N, which only you accept".
4. Write a second message on that thread. Its reply waits for your Approve as usual.

### 3. Done when, as of now
- **Met:** pressing "Plant and build" on /planning or on an idea shows it on its way at once. At the next pick the card is planted and the lead is queued on its thread with `build`.
- **Met:** a plan with no ADR, no question and no merge is approved at the next pick, with no desk item and one notification. Its thread says "Planted to build" and when it was approved.
- **Met:** a plan that drafts an ADR, asks a question, merges, or whose approval is refused waits on the desk, and its thread and desk item say why. The review made the refused case show on the thread too.
- **Met:** a second message on the same thread waits for Approve as before.
- **Your check:** a real plant through to its approval, on your phone (steps 1–3).

### 5. Decisions made along the way
- **One notification, the approval's.** The build path also sent "The lead answered you", with nothing waiting for you, minutes before the approval's own ping. ADR 57 item 4 asks for one. *The review.*
- **A refused approval reads "held for you" too.** Its desk item now uses the same ending as the other holds, so the thread shows the reason as well. The marker is now one constant (`planner.HELD`) instead of a string copied in two places. *The review.*

### 6. What next
- **Factory:**
  > Mark cards planted to build on the board with the hazard stripe, so I can tell which tickets ran without me reading their plan.
  > On a card planted to build, put a link to its mock-up in the "Planted to build" plate, so I can see what will be built without scrolling the thread.

### 8. How the work went
- The split held up: the lead built the runner side (f321-01) in 8 minutes on the first try. The page side (f321-02) cost the local model two timeouts before Sonnet finished it in 8 minutes.
- Neither ticket's tests covered a refused approval as the thread shows it, or how many notifications the owner gets. The review added both checks.

### 9. What clogged the factory line
- f321-02: 2 h 36 min of local attempts that timed out with the context full (129k of 130k tokens, with three big test files in `files:`). The card on your desk about big files filling the developer's window covers the fix.

<!-- runner report -->
<!-- /runner report -->
