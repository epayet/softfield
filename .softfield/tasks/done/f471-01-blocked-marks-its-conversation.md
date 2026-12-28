---
id: f471-01-blocked-marks-its-conversation
milestone: f471-i-don-t-think-the-blocked
area: factory
difficulty: 4
depends_on: [f457-03-job-said-on-the-ticket-page]
files:
  - factory_dashboard/coming.py
  - factory_dashboard/planning.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_blocked.py
---

### Goal
On the Planning desk, a card's conversation says when it is about a blocked ticket: a red side, and a line naming the ticket and why it stopped.

### Context
Read D1 and D2 in `.softfield/cards/f471-i-don-t-think-the-blocked.md`. The picture to build is the Proposed half of `.softfield/cards/f471-mockup/blocked-in-its-conversation.html`: copy its `is-blocked` and `blocked-line` CSS.
- `_blocked` in `factory_dashboard/blocked.py` gives one `DeskItem` per blocked ticket: its id (`title`), its reason (`words`), its page (`link`) and `fix_card`, the short key of the card whose thread the lead was asked on.
- `DeskItem` is in `factory_dashboard/coming.py`: add `blocked`, a tuple of those items, empty by default.
- In `desk` in `factory_dashboard/planning.py`, once `answers` and `blocked` have both been through `_acted_on`, a new function `_with_blocked` puts each blocked item on the answers row whose link is `/planning/<fix_card>`.
- In `factory_dashboard/templates/planning.html`, a row with proposals is drawn as an `article` of class `desk-box`, with its links side by side, never one inside the other. A row with a blocked ticket is drawn that way too, with or without proposals. The line goes between the conversation's link and the proposals'.
- The Blocked tickets section stays as it is: f471-02 removes it.

### Done when
- with f9-01-board blocked for "check-all failed", the runner's message about it on F9's thread and a lead's reply with a replan, F9's box in Your answers wanted has the red side and one line: "Blocked ticket", "f9-01-board" and "check-all failed", linking to the ticket's page; the replan's link is still there
- a reply with no proposal gets the red side and the line too
- while the lead is still looking, the box is dashed with its left side red, has the line, and isn't counted
- two blocked tickets of one card make two lines in the one box
- after Try again or Set aside is asked on the ticket, its line is dashed and says "Trying again at the runner's next pick" or "Set aside at the runner's next pick"
- a starred box keeps its stamp, and its left side is red
- another card's row, and a row whose blocked ticket is resolved, look as today
- at 390 px wide a long ticket name wraps, the page doesn't scroll sideways, and the line is at least 44 px high
- a browser test measures the left side's colour against the `--fail` token
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6468
gate_failures: ['stopped', 'task-tests']
tokens: 12252053
```
