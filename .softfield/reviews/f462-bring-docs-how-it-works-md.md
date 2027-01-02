# Review: F462, How it works: a short, current page for someone who has just read the README

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
"How it works" is now a short, current overview: an idea's path, what runs next, what happens on a failure, and what is asked of you.
It matches the plan: the page is the draft you approved, word for word. The card has no mock-up.

### 1. What changed
- `docs/how-it-works.md` is rewritten for someone who has just read the README: 62 lines instead of 78, with a smaller diagram and the board's own column names.
- It says the board's order decides what runs next. The old "lowest id first" is gone, and so are the results that stopped at the first milestone.
- In `docs/workflow.md`, step 1 of the "Per-task loop" now names the board's order too. No rule changed.

### 2. How to test it yourself
1. Open `docs/how-it-works.md` on GitHub, on your computer or your phone. Check that the diagram is drawn and easy to follow.
2. Read the page from the top, as someone who has just read the README would. Check that it is clear without opening the workflow page.

### 3. Done when, as of now
- **Met:** `docs/how-it-works.md` is the approved draft, word for word. It has 62 lines with the blank ones, a little over the "about 50" planned.
- **Met:** the page says the board's order decides what runs next, and has no results section.
- **Met:** nothing on the page contradicts `docs/workflow.md`, whose first step names the board's order too. The review compared the two, and checked the column names and the order across projects in the code.
- **Your check:** the diagram is drawn on GitHub, and the page is clear to someone new.

### 6. What next
- **Factory:**
  - Found on the page this one sends its reader to:
    > In `docs/workflow.md` (8 places) and `runner/instructions/task-format.md` (4 places), replace the old command name `runner` (`runner run`, `runner dashboard`, `runner check-all`) with `softfield`, because only `softfield` is installed and the steps to restore a backup name commands that don't exist.

### 8. How the work went
- The local model did it at the first attempt, in 12 minutes. The whole text was in the plan, so the ticket was a copy with nothing to guess.

<!-- runner report -->
<!-- /runner report -->
