# Review: F450, Approve a plan with a note, and a note box that works on a phone

- **Status:** reviewed on 2026-12-27, waits for the owner's sign-off.

## Sign-off sheet

### In short
You can approve a plan with your comments and a note: the lead works them in and the tickets are queued, with no second round.
It matches the plan and the mock-up in the tests. No real plan has gone through it yet, and no real phone keyboard has been tried.

### 1. What changed
- On a plan, a mock-up or a replan, a comment, another option or a note now shows "Approve with a note" (or "Approve with 2 changes and a note") in Approve's place, with a plain "Send back" after it.
- After the lead's reply the runner approves the plan by itself and sends you a notification. If the reply needs you, it waits on your desk and says why.
- On a phone, the open note box sits in the page after the points, so its buttons can be scrolled above the keyboard. Folded, the buttons wrap and none is cut off.
- Matches the mock-up, read from the code and the browser tests: the "Note…" picture is missing, because F449's proposal was settled before it was taken.

### 2. How to test it yourself
1. On your phone, open a plan that waits for you (F446's replan is one) and tap Note…. Type three lines and scroll: "Approve with a note" and "Send back" come above the keyboard.
2. Tap Note again: the box folds, and every button is whole.
3. On a plan you do want approved, press "Approve with a note". Its page says "Approved with a note" and shows your words, dashed until the runner takes them.
4. Wait for "The plan you approved with a note is queued". The card's thread says "Approved with your note", and its tickets say what your note asked.

### 3. Done when, as of now
- **Met:** on a 390 px screen, the open note box and its buttons fit in the space a keyboard leaves, and no button is cut off with the longest label (browser tests).
- **Your check:** the note box above a real phone's keyboard; a test browser has none.
- **Met:** a comment, another option or a note shows "Approve with …" beside "Send back" on a plan, a mock-up and a replan.
- **Met:** the lead's reply is followed by the approval, with nothing on the desk, a notification, and "Approved with your note" on the thread (tests, through the runner's own loop).
- **Your check:** the first real plan approved with a note, and whether its tickets say what you meant.
- **Met:** a reply that drafts an ADR, asks a question, or whose approval is refused waits on the desk with the reason (tests).
- **Met:** Send back sends what it did before, and the pages of an ADR, a merge and a seed have no "Approve with …" (tests).

### 5. Decisions made along the way
- **"What happens next" on the page has a line about approving with a note.** On a phone the explanation under the button is hidden, as in the mock-up, so nothing there said what the button does. *The review.*
- **While the card's ADR waits, the greyed-out button says why, on a phone too.** The plan only said it is disabled. *The lead, on f450-03.*
- **On a phone, the buttons sit a little closer together.** Now that they can wrap, this keeps the four of an untouched plan on one row. *Sonnet, on f450-05.*

### 6. What next
- **Factory:**
  - A small gap, older than this card:
    > When the lead's job fails after I send a proposal back or approve it with a note, give the proposal's page its buttons back with my words still in them, so one press sends it again: today the desk says "send it again", but the page only says "Sent back" or "Approved with a note", with no button (`proposal_state` in `runner/planner.py`).
  - The line:
    > Give a dashboard ticket of difficulty 4 or more only one attempt on Qwen, then the last attempt's agent: from 27 November to 27 December its second attempts there passed 0 times out of 20 and took about 15 hours.
  - Older code in the files it touched:
    > Simpler: `factory_dashboard/templates/proposal.html` writes the list "plan, mockup, replan" out six times; set it once at the top of the page from `NOTED_KINDS` in `runner/planner.py`, about 3 lines less and one place to change.
  - A feature idea:
    > On the thread of a plan I approved with a note, show what the lead changed because of it, each ticket's words before and after, so I can check my note was understood without opening the tickets.

### 8. How the work went
- Qwen's first version of the phone fix left the cut-off buttons as they were, and its test for them drew one comment and no note, so it passed. The checkpoint caught both, and f450-05 fixed them.
- The three tickets that followed for a developer each failed twice on Qwen, then passed on Sonnet in 9 to 11 minutes, for $0.38 to $0.83.

### 9. What clogged the factory line
- About 5 h 30 min of Qwen attempts that failed on f450-03, f450-04 and f450-05, three of them stopped at the 75-minute limit. The fix is the one-attempt idea under What next.

<!-- runner report -->
<!-- /runner report -->
