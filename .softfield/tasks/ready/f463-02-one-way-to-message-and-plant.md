---
id: f463-02-one-way-to-message-and-plant
milestone: f463-clean-ups-from-reviews-14
agent: lead
difficulty: 3
refactor: true
depends_on: []
files:
  - runner/threads.py
  - runner/planting.py
  - runner/approvals.py
  - tests/runner/test_planting.py
tests:
  - tests/runner/test_planting.py
  - tests/runner/test_threads.py
  - tests/runner/test_approvals.py
  - tests/runner/test_planner.py
  - tests/runner/test_requests.py
---

### Goal
One function queues a message for the lead, and a planted card's file is committed by the function that commits every other file of a request.

### Context
D2 and D3 in `.softfield/cards/f463-clean-ups-from-reviews-14.md`.
- **The message:** `def _tell_the_lead` and `def _send_back` in `runner/threads.py`, `def _send_planted` in `runner/planting.py` and `def _ask_for_the_plan` in `runner/approvals.py` each add a `plan_message` request, read it back, and finish it with `_plan_message`'s result. New in `runner/threads.py`: `_queue_message(conn, project_id, now, thread, words)`, which takes the message's value as a dict, does those steps and returns the result.
  - `_tell_the_lead`, `_send_back` and `_send_planted` call it. `_ask_for_the_plan` only has a text, so it calls `_tell_the_lead`.
  - `_send_planted` keeps the lane: it adds `planner.LANE` to the words before, and stars the thread after.
- **The card's file:** `def _plant_card` in `runner/planting.py` calls `_commit_file` from `runner/board.py`, already imported there. It still makes the cards' folder first, and puts the card on the board only after the commit.
- `GitError` and `with_trailers` stay imported in `runner/planting.py`: `def _drop_seed` uses both. Remove the imports nothing uses any more in the three modules.
- For the new test, make only git's `commit` fail (`Git.run` patched to raise `GitError` for it and to call the real one otherwise), so that the undo really runs. `test_a_split_whose_commit_fails_leaves_main_and_the_threads_as_they_were` in `tests/runner/test_planting.py` is the nearest example.

### Done when
- in the three modules, a `plan_message` request is added in `_queue_message` only
- `_plant_card` runs no git command itself
- a new test: a plant with "ask" whose commit fails is finished with the error, and leaves no card file, nothing staged, no card on the board and no message for the lead (it passes on main's code too)
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
