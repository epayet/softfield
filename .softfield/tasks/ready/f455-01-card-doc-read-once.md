---
id: f455-01-card-doc-read-once
milestone: f455-clean-ups-from-reviews-13
difficulty: 3
refactor: true
depends_on: []
files:
  - factory_dashboard/card.py
  - factory_dashboard/thread.py
  - tests/factory_dashboard/test_card.py
tests:
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
A card's page and its thread each read the card's doc from disk once, and take the note and who suggested the card from that text.

### Context
D1 in `.softfield/cards/f455-clean-ups-from-reviews-13.md`. In `factory_dashboard/card.py`, `def read_card_doc`, `def _note` and `def card_suggestion` each find and read the same file.
- One new private function there, `_doc_text(repo, thread)`, finds and reads the doc. It returns "" for no checkout, the general thread (`GENERAL`) or a file that can't be read (`OSError`).
- `_note` takes the text alone. `card_suggestion` takes the repo, the thread and the text: it still needs the repo to find the reviewed card's page.
- `read_card_doc` keeps its arguments and its answers: it reads the text once and passes it to both.
- `def thread_page` in `factory_dashboard/thread.py` calls `_note` and `card_suggestion` itself: it reads the text once with `_doc_text` and passes it to both. It can't use `read_card_doc`, which answers None for a doc with none of the three sections, even when a review suggested the card.
- For the new test, follow `test_a_review_s_card_says_who_suggested_it_with_a_link` in `tests/factory_dashboard/test_card.py`.

### Done when
- in `factory_dashboard/card.py`, one function reads the card's doc, and `_note` and `card_suggestion` read no file of the card's
- a new test: `read_card_doc`, on a review's card with an outcome and a note, returns the outcome, the note and "F286's review" (it passes on main too)
- a card with no doc, a project with no checkout and the general thread show what they show today, with no error
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
