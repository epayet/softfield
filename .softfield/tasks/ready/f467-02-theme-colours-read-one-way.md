---
id: f467-02-theme-colours-read-one-way
milestone: f467-clean-ups-from-reviews-16
difficulty: 3
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_thread_since.py
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_thread.py
  - tests/factory_dashboard/test_thread_since.py
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_proposal.py
---

### Goal
The dashboard's tests ask for a theme colour with `token_colour`, instead of each adding an element to the page and reading its colour.

### Context
D2 in `.softfield/cards/f467-clean-ups-from-reviews-16.md`. `def token_colour` in `tests/factory_dashboard/conftest.py` takes the page and a token's name (`"--hazard"`) and returns the colour as the browser computes it. It stays as it is. Search each file for `createElement` to find the copy.
- **One call replaces the script** in `test_send_with_comments_posts_one_request` (`tests/factory_dashboard/test_thread.py`), `test_the_owners_message_dashes_the_open_steps_without_a_reload` (`tests/factory_dashboard/test_thread_proposals.py`), `test_round_heading_and_quotes_use_tokens` (`tests/factory_dashboard/test_sheet.py`), `test_the_planning_room_draws_a_plate_on_every_panel` (`tests/factory_dashboard/test_planning.py`, `--plate`), and the one test in `tests/factory_dashboard/test_thread_since.py` that has it.
- **A helper that goes, its callers calling `token_colour`:** `_HAZARD` in `tests/factory_dashboard/test_base.py`, `good_colour` in `tests/factory_dashboard/test_meters.py` (two callers), `_token` in `tests/factory_dashboard/test_proposal.py` (six callers).
- **The script also measures other things:** it returns the drawn colours, and Python compares them with `token_colour`. These are `test_the_lines_have_their_colours_and_a_square_that_stays_square` and `test_on_a_phone_the_project_plates_fit_and_their_bars_are_ink` in `tests/factory_dashboard/test_reports.py`, and `test_the_updated_note_moves_nothing_and_reads_as_a_fact` in `tests/factory_dashboard/test_base.py`.
- **Leave every other `createElement`:** text boxes, a canvas, spacers. Leave `getPropertyValue('--…')` too: it reads the token as written in the CSS, not the computed colour.

### Done when
- in the listed files, no test adds an element to the page to read a theme colour
- `_HAZARD`, `good_colour` and `_token` are gone
- every test is still there, and each checks at least what it checked before, against the same tokens
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)
