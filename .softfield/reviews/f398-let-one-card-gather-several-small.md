# Review: F398, Simpler lines from reviews gather on one clean-up card, three at a time

- **Status:** reviewed in round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- A "Simpler:" idea on a review now has one button, "Add to clean-ups", beside "Edit first". Pressing it puts the line on the project's "Clean-ups from reviews" card, and no Claude job runs.
- The third line sends that card to the lead to plan and build: one plan, one review and one sign-off for three clean-ups. The next line starts a new card.
- Once added, the idea reads "Gathered · open its thread". The ones you planted before today still read "Planted", since each has its own card.
- Matches the mock-up. The after pictures show only lines that were already planted, so the new button itself was checked in the browser tests, not in a picture.

### 2. How to test it yourself
1. On your phone, open F398's planning thread. The idea below that starts "Simpler:" shows "Add to clean-ups" and "Edit first", and no Fast lane switch.
2. Press "Add to clean-ups". It says it is on its way; after the runner's next pick it reads "Gathered · open its thread".
3. Follow the link: the card is titled "Clean-ups from reviews", holds your line under Notes, and the lead isn't working on it.
4. Open M44's thread in travel-companion: ideas 2 and 3 read "M50 Planted" and "M49 Planted".
5. When a third line lands on a clean-up card, check that the lead plans it and that it is built without another press.

### 3. Done when, as of now
- **Met:** a "Simpler:" line joins the open clean-up card, or starts one, and queues no lead job.
- **Met:** the third line sends the card to be planned and built; the fourth starts a new card (in the tests; no real card has three lines yet).
- **Met:** the same line twice is "planted already" and writes nothing.
- **Met:** the plate shows "Add to clean-ups" and "Edit first" only, then "Gathered"; other plates are unchanged.
- **Your check:** the planner is told to write one ticket per line, marked as a refactor, with no mock-up. The first full clean-up card will show whether it does.
- **Met:** the runner and dashboard tests pass after the review's fixes.

### 5. Decisions made along the way
- **"Gathered" shows only for a line on a clean-up card.** The first version said it of every "Simpler:" line ever planted, such as M49 and M50, which have cards of their own. *The review.*
- **A weekly report's "Simpler:" idea gets the same single button.** The runner gathers it whichever button is pressed, so "Plant and build" there would have promised a plan that doesn't start. *The review.*
- **A line that any clean-up card already holds is not added again,** even when that card is full or done. The other option was to look only at the open card, which would let a finished clean-up come back. *Lead, f398-01.*
- **Extra lines you type with "Edit first" stay inside their own bullet.** The plan said the text goes in as sent, but a heading or a quoted status line in it could have changed the card. *Lead, f398-01.*

### 6. What next
- **Factory:** the clean-up card now waits quietly for its third line, so what's missing is seeing how full it is.
  > On the board and on a gathered idea's plate, show how many lines the clean-up card holds, like "2 of 3 lines", so I know when the next one sends it to the lead.
  > When a local attempt fails with its context almost full, give the next attempt to Sonnet instead of the local model again, so a page ticket doesn't spend another 20 minutes before it escalates.
  > Simpler: in `factory_dashboard/sheet.py`, `_milestone_spend` asks the database a second time whether developer jobs exist, but its first query already returns a developer row, at $0, whenever they do; drop that query, its branch and `seen_roles` (about 12 lines).

### 7. Left for later
- If you type a "Simpler:" line in the Plant box yourself and choose Build, the box says the lead will plan it, but it is gathered like the others. It is rare, and the card it lands on says so.
- If "Edit first" removes the word "Simpler:" from the start, the line is planted on a card of its own, as the plan's rule says.

### 8. How the work went
- The wrong "Gathered" passed every test because the test used an ordinary card's name as the clean-up card. Reading M44's live page showed it at once. The test now uses a real old plant as well.

### 9. What clogged the factory line
- About 1 h 20 on f398-02: the local model failed after an hour with its context full (130,282 of 130,304 tokens), then made no edit in 20 minutes. Sonnet finished it in 5 minutes for $0.23. The second idea above is the fix.

<!-- runner report -->
<!-- /runner report -->
