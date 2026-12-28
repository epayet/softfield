---
id: f471-02-no-blocked-section
milestone: f471-i-don-t-think-the-blocked
area: factory
difficulty: 4
agent: lead
depends_on: [f471-01-blocked-marks-its-conversation]
files:
  - factory_dashboard/blocked.py
  - factory_dashboard/coming.py
  - factory_dashboard/planning.py
  - factory_dashboard/overview_page.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_blocked.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
The Planning desk has no Blocked tickets section: a blocked ticket shows on its card's conversation, or on a red row of its own when it has none there.

### Context
Read D3 to D5 in `.softfield/cards/f471-i-don-t-think-the-blocked.md`. The picture is the Proposed half of `.softfield/cards/f471-mockup/blocked-in-its-conversation.html`.
- `_with_blocked` in `factory_dashboard/planning.py` (f471-01) puts a blocked item on its card's row. An item that finds no row there becomes an answers row itself: title the ticket's id, words "blocked ticket · " and its reason, or the on-its-way words alone once a button was pressed.
- The star button in `factory_dashboard/templates/planning.html` takes its card from a `/planning/` link; this row's link is the ticket's page, so it gets no star.
- What goes: the `blocked` group and its branch in the template, `blockedOnItsWay`, the CSS only they use, the fields of `DeskItem` and the Approve wording of `_acted_on` that D4 names. Search each class name before deleting its rule: `factory_dashboard/templates/ticket.html` has its own `.blocked` rules, and `.job-said` is shared with it.
- `BlockedFacts` and `get_blocked_info` stay whole for the ticket's page. The tests in `tests/factory_dashboard/test_blocked.py` that check the lead's first point, the replan on offer and a settled one through the desk's group now call `get_blocked_info`; `tests/factory_dashboard/test_tickets.py` covers the page's buttons and must pass unchanged.
- `desk` in `factory_dashboard/planning.py` and `factory_dashboard/overview_page.py` name the group in their comments.

### Done when
- `/planning` never says "Blocked tickets" and has no Try again, Set aside or Approve the lead's fix button
- a blocked ticket whose card's conversation is on the desk is counted once: one fewer than before when the lead has replied
- a blocked bug has a red row in Your answers wanted, after the answered conversations and before the dashed ones, linking to its page, counted, with no star
- a card's blocked ticket whose thread is archived, or has no message about it, gets the same row
- that row is dashed and not counted once Try again or Set aside was asked for its ticket
- the desk of a project with nothing blocked is as before, one empty group fewer
- no class, field or function that only the section used is left
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
