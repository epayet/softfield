# Milestone F463: Clean-ups from reviews: page words, messages to the lead, a card's commit

> **State:** idea · **Origin:** review · **From:** F419 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: in `tests/factory_dashboard/test_overview.py`, `row_text` and `_words` are the same function, and about ten tests strip a page's tags by hand with the same line; keep `row_text` and call it everywhere, about 4 lines less and one way to read a page's words. From F419's review.
- Simpler: `_tell_the_lead` and `_send_back` in `runner/threads.py`, and `_send_planted` in `runner/planting.py`, each write a message request, read it back and finish it with the same lines; make it one function in `runner/threads.py`, about 10 lines less. From F445's review.
- Simpler: `_plant_card` in `runner/planting.py` writes, commits and undoes its card's file by hand; let it use `_commit_file` from `runner/board.py`, which does the same, about 8 lines less. From F445's review.
