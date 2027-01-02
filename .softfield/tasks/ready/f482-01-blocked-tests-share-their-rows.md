---
id: f482-01-blocked-tests-share-their-rows
milestone: f482-clean-ups-from-reviews-20
agent: developer
difficulty: 3
depends_on: []
tests_only: true
files:
  - tests/factory_dashboard/test_blocked.py
  - tests/factory_dashboard/test_tickets.py
tests:
  - tests/factory_dashboard/test_blocked.py
  - tests/factory_dashboard/test_tickets.py
---

### Goal
The tests of a blocked ticket write its rows through the helpers that are there, instead of by hand.

### Context
D1 and D2 in `.softfield/cards/f482-clean-ups-from-reviews-20.md`. Search both files for `metrics.add_planner_message(` and `metrics.upsert_owner_item(`; don't read them whole.
- **First add one helper** to `tests/factory_dashboard/test_blocked.py`, under `def _ask`: `_says(db_path: Path, card: str, author: str, ago: timedelta, text: str, **reply: Any) -> None`, one message on a card's thread through `_write`. `reply` is `points=` and `proposals=`.
- **In `tests/factory_dashboard/test_blocked.py`:**
  - a message written by hand becomes a `_says` call, with the same author, time and words
  - `_blocked_with_a_fix` replaces the rows of F9's blocked ticket, the runner's look and the lead's reply in `test_a_card_blocked_ticket_the_lead_answered_is_counted_once` (after `before` is read), in the "archived" case of `test_a_cards_blocked_ticket_with_no_row_there_gets_its_own`, and in `test_two_blocked_tickets_of_one_card_make_two_lines`, whose second ticket is one `_block` and one `_says`
- **In `tests/factory_dashboard/test_tickets.py`,** the five tests about `f21-03-trim-owner` blocked start with `_changed_nothing(db_path, "", "f21-03-trim-owner", "f21-lead-briefs")`. The thread's messages are `_says` calls, and the open answer is `_ask`, both imported from `tests/factory_dashboard/test_blocked.py`. To resolve the item, do as `test_a_resolved_blocked_ticket_looks_normal` does.
- **Leave `test_blocked_bug_ticket_page_has_no_card_links` by hand:** it checks another reason, which `_changed_nothing` doesn't write.

### Done when
- in `tests/factory_dashboard/test_blocked.py`, `metrics.add_planner_message(` is in `_says` and `_blocked_with_a_fix` only, and `metrics.open_db(` in `_blocked_with_a_fix` only
- in `tests/factory_dashboard/test_tickets.py`, `metrics.add_planner_message(` is nowhere, and `metrics.upsert_owner_item(` is in `_changed_nothing` and the bug ticket's test only
- no test is removed, and every assertion stays word for word
- the listed `tests:` pass, before and after the change, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)
