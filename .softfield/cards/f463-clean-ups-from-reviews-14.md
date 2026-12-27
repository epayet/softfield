# Milestone F463: Clean-ups from reviews: page words, messages to the lead, a card's commit

> **State:** ready · **Origin:** review · **From:** F419 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: in `tests/factory_dashboard/test_overview.py`, `row_text` and `_words` are the same function, and about ten tests strip a page's tags by hand with the same line; keep `row_text` and call it everywhere, about 4 lines less and one way to read a page's words. From F419's review.
- Simpler: `_tell_the_lead` and `_send_back` in `runner/threads.py`, and `_send_planted` in `runner/planting.py`, each write a message request, read it back and finish it with the same lines; make it one function in `runner/threads.py`, about 10 lines less. From F445's review.
- Simpler: `_plant_card` in `runner/planting.py` writes, commits and undoes its card's file by hand; let it use `_commit_file` from `runner/board.py`, which does the same, about 8 lines less. From F445's review.

## Expected outcome
The same behaviour from less code: the Overview's and the meters' tests read a page's words with one function, every message the runner queues for the lead goes through one function, and a planted card is committed like any other file. Nothing changes on a page.

## Done when
- `row_text` is the one function that turns HTML into words in `tests/factory_dashboard/test_overview.py` and `tests/factory_dashboard/test_meters.py`; `_words` is gone (f463-01)
- one function in `runner/threads.py` queues a message for the lead, and the four places that did it by hand call it (f463-02)
- `_plant_card` commits its card with `_commit_file`, and a test shows a plant whose commit fails leaves nothing behind (f463-02)
- all gates pass

## What I found (2026-12-27)
- **The first note's lines have moved:** since F419's review, F446 (its ticket for the meters) took `_words` and most of the hand-written lines to `tests/factory_dashboard/test_meters.py`: 15 there, and four left in `tests/factory_dashboard/test_overview.py`. The meters' tests import `row_text` already.
- **Two lines there do something else** and stay: one replaces a tag with nothing instead of a space, one only strips its ends.
- **`row_text` also decodes `&#39;` and the like,** which the hand-written lines don't. No assertion in the two files looks for such a code.
- **Other test files have a copy too** (`tests/factory_dashboard/test_queue.py`, `tests/factory_dashboard/test_history.py`, `tests/factory_dashboard/test_card.py` and more). The note names one file: they are left alone.
- **A fourth copy of the message:** `_ask_for_the_plan` in `runner/approvals.py` has the same lines as the three the note names. `plan_first_card` in `runner/setup.py` only adds the request, for the next pick to apply: not a copy.
- **`_commit_file` does what `_plant_card` does by hand:** the same add, commit, trailers and undo, and it removes a file that wasn't there before. No test covers a plant whose commit fails.
- **Near it in the queue, any order works:** f268-02, f211-01 and f211-02 change the same runner modules; f431-01, f440-16 and f451-03 change the meters' tests.

## Decisions
- **D1.** `row_text` stays in `tests/factory_dashboard/test_overview.py`, where the meters' and the away tests import it from.
- **D2.** `_queue_message(conn, project_id, now, thread, words)` in `runner/threads.py` adds the request, reads it back, finishes it and returns the result. `_tell_the_lead`, `_send_back` and `_send_planted` call it; `_ask_for_the_plan` calls `_tell_the_lead`.
- **D3.** `_plant_card` calls `_commit_file`. It still makes the cards' folder first and puts the card on the board after.
- **D4.** The two runner notes share a ticket, as both change `runner/planting.py`. It is the lead's: `runner/` is protected.
- **Builds on** `_plan_message` and `_commit_file`; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f463-01-page-words-read-one-way (developer, tests only): D1
- f463-02-one-way-to-message-and-plant (lead, refactor): D2, D3
