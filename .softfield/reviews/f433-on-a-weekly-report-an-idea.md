# Review: F433, A weekly report's plates show the same edges as a review's

- **Status:** reviewed on 2026-12-27, waits for the owner's sign-off.

## Sign-off sheet

### In short
On a weekly report, idea and memory plates now show the same edges as on a review: their area's colour, dashed yellow on their way, yellow in the fast lane.
It matches the plan; there was no mock-up.

### 1. What changed
- An idea you send from a report gets the dashed yellow edge at once, and its Fast lane switch turns the edge yellow. Before, neither showed.
- At rest, a project's own idea has a green left edge and a memory line a purple one. A factory idea's stays yellow, because the factory's colour is the same yellow; it is only a little thicker.
- 3 lines of the dashboard's stylesheet are gone.
- The before and after pictures were taken after this review, so it hasn't compared them.

### 2. How to test it yourself
1. Open Reports, the week of 14 Dec, and scroll to "Ideas for the factory". Turn on Fast lane on an idea: all its edges turn yellow. Turn it off again: only the left edge stays yellow.
2. On the same page, look at the plates under Memory: a purple left edge on those you haven't dropped, grey on the two you dropped.
3. Choose travel-companion for the same week. Its idea has a green left edge, which stays green with Fast lane on while the other edges turn yellow.
4. When there's an idea you want, press Plant: the plate turns dashed yellow, its left edge staying solid.

### 3. Done when, as of now
- **Met:** on a report, an idea on its way has a dashed yellow edge, read from what the browser draws.
- **Met:** on a report, an idea's Fast lane switch turns its edge yellow, and the left edge keeps its area's colour.
- **Met:** on a report, a plate at rest has a 4px left edge in its area's colour, for ideas and memory lines.
- **Met:** all 6,616 runner and dashboard tests pass, with the lint and format checks, and the type check on the files this review changed.

### 5. Decisions made along the way
- **The left edge is tested on a travel-companion idea and a memory line, not on a factory idea as the ticket asked.** The factory's colour and the "on its way" yellow are the same, so a mix-up between them would have passed. *The review.*

### 6. What next
- **Factory:**
  - Older code in the tests it touched:
    > Simpler: in `tests/factory_dashboard`, about seven tests still work out a theme colour by hand in the browser (in `test_reports.py`, `test_thread.py`, `test_thread_since.py`, `test_thread_proposals.py`, `test_sheet.py` and `test_base.py`); let them call `token_colour` from `conftest.py`, about 15 lines less.

### 8. How the work went
- The stylesheet change was right at the first attempt, on the local model. Its two tests were weaker than they looked: one stored a result the runner never writes, so it checked a refused idea, and both copied setup the file already had. This review rewrote them, about 50 test lines shorter, and saw both fail with the old borders put back.
- The plan said yellow would only mean "on its way" or "fast lane". It missed that the factory's own colour is that yellow, and the ticket's colour check inherited the mistake.

<!-- runner report -->
<!-- /runner report -->
