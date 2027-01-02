# Review: F207, Every lead reply and proposal review opens with In short

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
The lead's replies and its proposals' reviews now open with a short "In short" above the points, and the lead is told to say there what it needs from you.
It follows its plan and its mock-up; no reply has been written under the new rule yet.

### 1. What changed
- On a conversation, a lead reply with points shows its short text open, in a striped "In short" plate above them. It used to hide in a closed "Full reply" fold. A text over 400 characters, as some old replies have, keeps the fold.
- On a proposal's review, the same plate sits under the header, above a mock-up's picture: what approving does, and its main cost or risk. Proposals written before today have none, except this card's own plan.
- The lead is now told what to write there: what it found or recommends, and what it needs from you, naming each question by its point number. A reply of one point has no summary.
- The reply that sets up a new project, and its first ADR, get the same two summaries.

The pictures of both pages were taken after the review.

### 2. How to test it yourself
1. Send a message on any card that needs more than a one-line answer. The reply opens with In short, says what it comes to and what it needs from you, and names any question by its point number.
2. Open the review of the next plan the lead drafts: In short is under the header and says what approving does, with its main cost or risk. On its mock-up's review, it says what the picture shows.
3. On your phone, open the plan on F207's own conversation, and press ▶ a few times: In short stays while the points change.

### 3. Done when, as of now
- **Met:** a lead reply with points and a text of up to 400 characters shows it open in the plate, above the points, in older messages too (F474's conversation, and the tests).
- **Met:** a longer text keeps the closed "Full reply" fold, and a reply with no points shows its text as before (the tests).
- **Met:** a proposal with a summary shows it under the header, above a mock-up's picture; one without has no plate (F207's plan, and the tests).
- **Met:** on a phone, the plate stays in place while ◀ ▶ step through the points (browser tests at 390 px on both pages).
- **Met:** the lead is asked for both summaries, and a proposal whose summary isn't text is refused with a note (the tests).
- **Your check:** a real reply's In short says what it comes to and what it needs from you, with each question's number.
- **Your check:** a real plan's In short says what approving does and its main cost or risk, and its mock-up's says what the picture shows.

### 5. Decisions made along the way
- **A new project's setup writes the two summaries too.** The plan named only the planning prompt, but the setup's reply and its ADR show on the same pages. *The review.*
- **A card or ticket number in a proposal's In short is a link with its name.** The key points under it already do this; the plan didn't say. *The review.*

### 6. What next
- **Factory:**
  - Builds on this card:
    > On the Planning desk, show each waiting proposal's In short under its title, so I can tell from the list what approving does before I open it.
  - Older complexity in a file this card touched:
    > Simpler: `proposal_review` in `factory_dashboard/proposal.py` builds the names of cards, tickets and ADRs by hand where `_names` in `factory_dashboard/thread_messages.py` does it already, and sorts the key points twice; call `_names` and drop the first sort, about 12 lines less.

### 8. How the work went
- The page ticket failed three times on the local model. Its "long" test text was 370 characters where the rule starts at 400, and it changed a test helper other tests share. Opus finished it, and the developers' notes now say how to build a text of a known length.
- The card's two halves didn't wait for each other, so the plate on proposals was live from 10 November with nothing to show until today.
- This review removed two tests that repeated what a third one checks.

### 9. What clogged the factory line
- Three failed attempts on the page ticket took the local model about 2 hours. The note added to the developers' page is the fix.

<!-- runner report -->
<!-- /runner report -->
