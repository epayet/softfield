---
id: f447-03-card-docs-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 5
max_diff: 4000                      # a move counts its lines twice: removed and added
depends_on: [f447-02-small-cycles]
commands: [cp, sed -i]
files:
  - runner/milestone.py
  - runner/card_docs.py
  - runner/review_job.py
  - runner/planner_job.py
  - runner/session.py
  - runner/setup.py
  - runner/owner.py
  - runner/requests.py
  - runner/approvals.py
  - runner/board.py
  - runner/planting.py
  - runner/loop.py
  - runner/pick.py
  - runner/factory_plan.py
  - runner/backfill.py
  - runner/cli.py
  - factory_dashboard/board.py
  - factory_dashboard/card.py
  - factory_dashboard/merges.py
  - .softfield/project.toml
tests:
  - tests/runner/test_milestone.py
  - tests/runner/test_card_docs.py
  - tests/runner/test_review_job.py
  - tests/runner/test_approvals.py
  - tests/runner/test_board.py
  - tests/runner/test_owner.py
  - tests/runner/test_planner.py
  - tests/runner/test_planting.py
---

### Goal
Reading a card's doc (its header, title and sections, whether it is signed off, its sign-off sheet) and its tickets' files lives in `runner/card_docs.py`, with its tests in `tests/runner/test_card_docs.py`; nothing the runner or the dashboard does changes.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D1–D8). The worked example of a move is F290: `git log --stat --grep=f290-02`.
- To move from `runner/milestone.py`: `def all_footers`, `def footer_fields`, `def footer_tokens`, `def _commit_time`, `def _section`, `def milestone_doc`, `def _header`, `def milestone_after`, `class Card`, `def card`, `def signed_off`, `def waits_for`, `def signoff_sections`, `def _first_line_in`, `def _ticket_milestones`, `def _done_tickets`, with the patterns and constants they read (`SIGNOFF_SECTIONS`, `CARD_STATES`, `CARD_RESERVE_RE` among them), and `_BUILDING` and `WAITS`, which `runner/review_job.py` and `runner/owner.py` read.
- From `runner/review_job.py`: `def merge_card`, a ticket file's card.
- What stays in `runner/milestone.py`: `def milestone_metrics`, `def milestone_summary` and all that takes a session.
- The new module imports `runner/gitops.py` and `runner/tasks.py`, nothing higher.
- Callers that imported these inside a function import them at the top: `runner/review_job.py` (5 of its 7), `runner/planner_job.py` (2), `runner/session.py`'s `def sync_cards`, `runner/setup.py`, and the two of `card` and `waits_for` that F445 moved out of `runner/loop.py`. Eleven in all.
- `runner/requests.py`, `runner/approvals.py`, `runner/board.py` and `runner/planting.py` reach them as `milestone.card`, `milestone.Card`, `milestone.milestone_doc` and `milestone.milestone_after`: through `card_docs` now. Those that then use nothing else of `runner/milestone.py` stop importing it.
- The tests of approvals, the board, the owner, the planner and planting read a card with `milestone.card` to check their own results: they stay where they are and import `card_docs` instead.
- `runner/review_job.py` has local variables named `card`: import the module or the name so that none is shadowed.
- D7 for each count, then D8.

### Done when
- `runner/card_docs.py` holds those functions and imports none of `runner/session.py`, `runner/loop.py`, `runner/milestone.py` or a job module
- `runner/owner.py` doesn't import `runner/milestone.py`
- the table's total is 11 lower
- the tests about these functions are in `tests/runner/test_card_docs.py` (another module's test that only reads a card through them stays), none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
