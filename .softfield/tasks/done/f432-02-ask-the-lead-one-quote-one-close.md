---
id: f432-02-ask-the-lead-one-quote-one-close
milestone: f432-clean-ups-from-reviews-7
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/static/idea.js
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
On a memory suggestion, the Ask the lead box's quoted line is built by one function, and the box is opened and closed by one function.

### Context
D4 in `.softfield/cards/f432-clean-ups-from-reviews-7.md`. All the code is in `factory_dashboard/static/idea.js`, lines 110 to 194; the markup is `factory_dashboard/templates/_partials/memory_line.html`, which doesn't change.
- `memoryAskQuote(plate)` returns the quoted line followed by a blank line, or an empty string when the plate has no words. `memoryAsk` and `memoryAskSend` both call it.
- `memoryAsking(plate, on)` shows or hides the box, its hint, Send and Cancel, and does the opposite to the Ask the lead button. `memoryAsk`, `memoryAskSend` and `memoryAskCancel` call it. Follow `memoryEditing` (line 78), which does this for Edit.
- Closing also empties the box, after a Send and after a Cancel.
- **Keep the names `memoryAsk`, `memoryAskChanged`, `memoryAskSend` and `memoryAskCancel`: the template calls them.**
- The tests to follow are in `tests/factory_dashboard/test_memory.py`, lines 667 to 831.

### Done when
- the quoted line is built in one place in `factory_dashboard/static/idea.js`, and the box's `hidden` is set in one place
- a new browser test, on the plate `#memory-f290-r1`: Ask the lead, then Cancel, hides the box, Send and the hint and shows Ask the lead again; pressing it again opens the box on the quoted line alone
- a new browser test: words typed after the quote, then Send, post a `text` that is exactly the quoted line, a blank line and those words, the quote once; the box is then hidden and Ask the lead shows again
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 837
gate_failures: []
tokens: 718454
```
