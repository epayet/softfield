---
id: f440-10-desk-says-it-once
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 5
depends_on: []
files:
  - factory_dashboard/planning.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_sheet.py
---

### Goal
On the Planning desk, a row no longer repeats what its group's heading says, and fits on one line on a wide screen.

### Context
The picture to build is Proposed under "/planning" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D4 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- In `factory_dashboard/planning.py`: `def _reviewed_words`, `def _ripe`, `def _ripe_takes_its_thread` and `def _seeds` write the words. The template already draws no words line when they are empty.
- In `factory_dashboard/templates/planning.html`: the two tiles are `#factory-now` and `#lead-window`.
- The tests that pin the old words are found by "waits for your sign-off" in `tests/factory_dashboard/test_planning.py` and `tests/factory_dashboard/test_sheet.py`. In the second, the sheet's own sentence stays: only the desk row's words change.

### Done when
- a To sign off row says "reviewed 3.8 h ago", or "reviewed" when no time is known; one whose lead replied says "the lead replied 2 h ago"; its Since the review line and its proposals stay
- a seed's row has its title only; its group's heading is unchanged
- from 700 px wide, a row with only a title and its words has them on one line, the words on the right; a long title wraps and never covers them; on a phone they stay on two lines
- every row is still at least 44 px high, and its star stays where it is
- The factory now has no "No other reply in line."; with replies in line it still says how many
- the lead's window no longer says "planning may go past the 75% line, the factory stops there"
- the reset times in the lead's window stay; its words about the pace are f440-16's, so leave them as they are
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 5105
gate_failures: ['lint', 'stopped']
tokens: 10557485
```
