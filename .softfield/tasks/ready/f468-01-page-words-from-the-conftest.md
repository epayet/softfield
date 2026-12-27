---
id: f468-01-page-words-from-the-conftest
milestone: f468-clean-ups-from-reviews-17
difficulty: 3
tests_only: true
depends_on: [f463-01-page-words-read-one-way]
files:
  - tests/factory_dashboard/conftest.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_away.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_thread_messages.py
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_thread_since.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_away.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_thread_messages.py
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_thread_since.py
---

### Goal
The dashboard's tests turn HTML into its words with one function, `_text`, in their conftest.

### Context
D1 in `.softfield/cards/f468-clean-ups-from-reviews-17.md`. Four functions do the same thing. The files are long: search for the names, don't read them whole.
- **Move** `def _text` from `tests/factory_dashboard/test_planning.py`, unchanged, to `tests/factory_dashboard/conftest.py`, beside `token_colour`, with its import of `unescape`.
- **Delete the three others** and make their callers call `_text`:
  - `def row_text` in `tests/factory_dashboard/test_overview.py`, also used in `tests/factory_dashboard/test_away.py` and `tests/factory_dashboard/test_meters.py`
  - `def _words` in `tests/factory_dashboard/test_card.py`
  - `def _words` in `tests/factory_dashboard/test_reports.py`
- **Import `_text` from the conftest, not through another test file,** in every file that uses it. Eight files import it from `tests/factory_dashboard/test_planning.py` today: the meters, coming, proposal, sheet, thread, thread messages, thread proposals and thread since tests take it from there.
- **Leave these alone, they do something else:** `def _words` in `tests/factory_dashboard/test_thread.py` (it cuts a form's opening tag first) and in `tests/factory_dashboard/test_board.py` (it reads a card in the browser).
- Never replace the bare string `_text(` across a file: `inner_text(` contains it.

### Done when
- `_text` is defined once in `tests/factory_dashboard`, in its conftest, and no test file imports it from another test file
- `row_text` is gone, and `_words` is gone from the card's and the reports' tests
- no test is removed and no assertion changes, except for the function's name
- imports nothing uses any more are gone
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)
