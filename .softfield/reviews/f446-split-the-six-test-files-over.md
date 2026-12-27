# Review: F446, Split the oversized test files by what they test

- **Status:** reviewed on 2026-12-27, two rounds: the first round's two small fixes are merged, nothing is open, and it is ready for your sign-off.

## Sign-off sheet

### In short
The five oversized test files are split along the code they test, no test file is over its limit, and the dashboard behaves as before.
It matches the plan; there was no mock-up, as nothing on screen changes.

### 1. What changed
- Nothing you should notice on the pages: tests and code were moved, not rewritten.
- The largest test file, the scheduler's, went from 10,148 lines to 3,763. No file is on the size check's list of exceptions any more, so the list is gone.
- Four parts of the dashboard now have a file of their own: the allowance meters, While you were away, blocked tickets, and what a card holds for the developers.
- A test file may now be named after a page's script, style sheet or template, as you accepted in ADR 68.

### 2. How to test it yourself
1. On your phone, open the Overview: the allowance meters and While you were away read as they did before.
2. Open Planning: the lead's window and your desk look the same.
3. Open the Board and press "developer's view": the cards still light up or fade by what the developers can do.
4. The next time a ticket is blocked, open it from your desk: its reason, the lead's fix and its buttons are there.

### 3. Done when, as of now
The card has no Done when of its own; these are its plan's promises.
- **Met:** move only. The review had git mark every line that only moved, in each of the first eleven tickets that moved tests or code, and read the last one's move line by line: what is left is imports, headings, descriptions and the file a function is reached through.
- **Met:** no test's body changed, and none was dropped in a move. All checks pass, end-to-end tests included.
- **Met:** every test file is under 4,000 lines.
- **Met:** the four new dashboard files don't import the page they came from.
- **Met:** the waiting tickets and the developers' notes name the new files. The few that name a test which no longer exists were out of date before this card.
- **Met:** nothing is left behind: the two scratch files one ticket had put on main are gone.
- **Met:** the scheduler's test file has room for the tickets that add to it: 237 lines to spare, up from 65 before the last move. The plan expected about 450.
- **Your check:** the Overview, Planning, the Board and a blocked ticket's page read as before in real use. The review read the Overview, Planning, the Board, the History and a finished ticket's page on the live data; no ticket is blocked today, so that part rests on the tests.

### 5. Decisions made along the way
- **The tests of a job that stops at Claude's limit went to the Claude job's test file.** The plan had them with the other waits, but F445 had since given that code its own file. *The lead, on f446-13.*
- **The tests of pushing and of the before and after pictures stay with the scheduler.** They would make more room, but the code they call is in the scheduler's own file. The other option was to move that code too, which is more than this card asked. *The review.*

### 6. What next
- **Factory:**
  - A warning before a file blocks a ticket:
    > When a merge leaves a file within 100 lines of its size limit, put it on the lead's list for a planned split: today the size check says nothing until a ticket goes over, and that ticket is then blocked with no retry (`runner/gates.py`).
  - Older code in the files it touched:
    > Simpler: `_status` in `tests/factory_dashboard/test_app.py` and in `tests/factory_dashboard/test_overview.py` read the top bar with the same 27 lines, but for one check only the first makes; keep the stricter one in `tests/factory_dashboard/conftest.py`, about 27 lines less.
    > Simpler: `_words` in `test_card.py` and `test_reports.py` and `_text` in `test_planning.py` (all in `tests/factory_dashboard/`) are `row_text` of `test_overview.py` under other names; keep one in `tests/factory_dashboard/conftest.py`, about 10 lines less.

### 8. How the work went
- Fifteen tickets for $22.12, two of them this review's fixes ($0.63), in just over an hour and a half of jobs; the plan expected $15 to $35 and three hours. Sonnet did thirteen, Opus two.
- The first ticket was blocked once: it changed a check and the check's setting together, and the check that judges a ticket still runs the old code. The setting moved to the next ticket, and it passed.
- One ticket left two scratch files it could not delete, each saying "delete this file", and every check passed. Only reading the list of changed files showed them.

<!-- runner report -->
<!-- /runner report -->
