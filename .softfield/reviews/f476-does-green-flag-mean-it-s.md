# Review: F476, The pace flag is green only when well under the pace, yellow at normal pace

- **Status:** reviewed in one round on 2026-12-29; waits for the owner's sign-off.

## Sign-off sheet

### In short
A meter's flag is green only from 15 points under today's pace. Closer than that it is yellow, and it shows where over pace starts.
It matches the plan and the mock-up.

### 1. What changed
- At normal pace, the flag is yellow and the green stripes are gone. Claude's week shows it now: 11% used, with today's pace at 16%.
- From 15 points under the pace, the flag and stripes are green, as before. Over the pace, nothing changed.
- The Overview, Planning and the History's "When it was picked" follow the same rule, for Claude's week and Copilot's month.
- "How to read the allowance" and the History's key say what each flag means. No line, plate or number was added.

Matches the mock-up. The pictures show the yellow flag only: Claude's week is 5 points under its pace, and Copilot's month is in its last days, when it has no flag.

### 2. How to test it yourself
1. On your phone, open the Overview and find Claude's week under Agent allowance: while it is less than 15 points under the pace, its flag is yellow with no green stripes. Planning shows the same under The lead's window.
2. Under the meters, open "How to read the allowance": check that the yellow flag and green flag lines are clear to you.
3. Open History, choose the last 24 h, and open "When it was picked" on a job from the evening of 28 December: Copilot's month (45%, pace 100%) has a green flag and stripes, and Claude's week a yellow flag.
4. To see green on the Overview, look again once Claude's week is 15 points under its pace: if it stayed at 11%, that would be from about 06:30 on Wed 30 Dec.

### 3. Done when, as of now
- **Met:** at 15 points or more under today's pace, green stripes run up to a green flag (tests, in a browser).
- **Met:** closer than 15 points, the flag is yellow at today's pace with no stripes (the live pages' pictures, and tests).
- **Met:** over the pace, the yellow flag and yellow stripes are as they were (tests).
- **Met:** the Overview, Planning and the History's "When it was picked" agree, on Claude's week and Copilot's month: one function decides for all three.
- **Your check:** the two flag lines in "How to read the allowance" are clear to you. They have the mock-up's words, and are no longer in total than before.
- **Met:** nothing else is written: at normal pace there is no new line or plate, and today's pace stays drawn, not written.

### 6. What next
- **Factory:**
  - From how this ticket went:
    > When a ticket asks for a test that rests on worked-out numbers (a date, a percentage, a pace), have the plan give the exact input and result for every page it names: on F476 the ticket gave them for the Overview and Planning but not for the History, and the local model lost two attempts, 2 hours, on that one test (`runner/instructions/task-format.md`).
  - Older complexity in a file this card touched:
    > Simpler: in `factory_dashboard/templates/_partials/allowance_bar.html`, `pace_plate` writes the "lead tickets wait until about …" plate out twice, word for word, for a week at its limit; test `wp.limit` once instead, about 2 lines less and one place to change.

### 8. How the work went
- The pages were right, but the tests claimed more than they checked. The one for "exactly 15 points under" really measured 25, and the one for 14 measured 5. The review rewrote them at exactly 15 and 14.
- No test looked at the yellow flag in a browser, or at normal pace with "keep board order" on, though the ticket asked for both. The review added them, and saw them fail with the new rule taken out.

### 9. What clogged the factory line
- 2 hours: the local model failed twice on the same History test, then Sonnet finished the ticket in 5 minutes. Giving that test's numbers in the ticket would have helped; it is suggested under What next.

<!-- runner report -->
<!-- /runner report -->
