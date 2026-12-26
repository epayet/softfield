# Milestone F432: Clean-ups from reviews: checkpoint shadow, Ask the lead box, Plant box tests

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F345 · **Edited:** no
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: remove the checkpoint's shadow from `runner/review_job.py` (`shadow_checkpoint`, `_shadow`) and its tests: it ran once, on 2 October, and the bench replaced it (ADR 16 item 10); about 50 lines of code less, plus its tests. From F345's review.
- Simpler: in factory_dashboard/static/idea.js, memoryAskSend builds the quoted line again as memoryAsk does and closes the box again as memoryAskCancel does; share one function for each, about 15 lines less. From F380's review.
- Simpler: in tests/factory_dashboard/test_planning.py, merge the four tests of the Plant box as it opens (the send button's words, its class, its line and the lane switch off) into one that reads the page once, about 25 lines less. From F197's review.

## Expected outcome
Less code to read, and nothing you see changes. The runner loses a review job that ran once and has been off since October. The Ask the lead box on a memory suggestion quotes its line and closes itself in one place. One test reads the Plant box as it opens, where four did.

## Done when
- `shadow_checkpoint`, `_shadow` and the `checkpoint-shadow` role are gone from `runner/review_job.py`, with their tests; a stand-in's checkpoint, a pre-review and the bench's review replays work as before (f432-01)
- a read-only review that is refused or fails still leaves its job, its note and its refusal, and a test says so (f432-01)
- in `factory_dashboard/static/idea.js`, the quoted line is built once and the Ask the lead box is opened and closed by one function (f432-02)
- one test in `tests/factory_dashboard/test_planning.py` checks the Plant box's button, its line and its lane switch as the box opens (f432-03)
- all gates pass

## What I found (2026-12-25)
- **The shadow ran once:** the database has one `checkpoint-shadow` job, passed, on 2026-10-02.
- **What its code shares:** `_read_only_review`, `_answer_json`, `_FENCED_JSON`, `_merge_files` and `SHADOW_NOTE_MAX` sit in the shadow's section, but the stand-in, the pre-review or the bench use them.
- **The bench uses its prompt:** `runner/bench.py` replays checkpoints with `prompts.CHECKPOINT_SHADOW`.
- **What only its tests check:** that a read-only review refused or failed leaves its outcome, its note and, when refused, a refusal for the allowance; and that its reading of the month is kept. `test_a_failed_pre_review_writes_nothing` checks none of these.
- **Its test helpers are shared:** `COPILOT`, `COPILOT_RESETS`, `_fake_copilot` and `SHADOW_FINDING` in `tests/runner/test_loop.py` serve the stand-in's and the pre-review's tests. `_shadowed`, `_checkpoint_changes` and `_fake_copilot`'s `act` serve the shadow's only.
- **A setting left behind does no harm:** `_roles` in `runner/config.py` takes any role name, so a machine file that still says `checkpoint-shadow = []` loads.
- **Ask the lead:** `memoryAsk` and `memoryAskSend` build the same quoted line, `memoryAskSend` and `memoryAskCancel` close the box with the same lines. No test presses this box's Cancel, nor checks that the box closes after Send.
- **The four Plant box tests** are `test_the_send_button_says_what_it_will_do`, `test_the_send_button_is_go_when_ask_or_build`, `test_the_hint_explains_the_chosen_way` and `test_the_lane_switch_is_off_when_the_box_opens`: each loads the page to read one element.
- **Seen, not fixed here** (they change behaviour): Send pressed on the quote alone sends the line twice (the trimmed box no longer starts with the quote and its blank line); and what a stand-in or a pre-review leaves in the tree would go in its commit (`commit_all`), as only the shadow dropped it.

## Decisions
- **D1.** The shadow goes: its two functions, its role, its call after a checkpoint, its three tests. This ends ADR 16 item 10's "the shadow's code stays, unused".
- **D2.** History stays readable: the `checkpoint-shadow` names in `factory_dashboard/history.py`, `factory_dashboard/line.py` and `runner/backfill.py` stay, for the job of 2 October.
- **D3.** `prompts.CHECKPOINT_SHADOW` keeps its name, as f163-01 and f431-02 wait and name it; its comment says the bench uses it. `SHADOW_NOTE_MAX` becomes `NOTE_MAX`, and the tests' `SHADOW_FINDING` becomes `COPILOT_FINDING`.
- **D4.** In `idea.js`, `memoryAskQuote(plate)` returns the quoted line with its blank line, or an empty string; `memoryAsking(plate, on)` shows or hides the box and its buttons, as `memoryEditing` does for Edit.
- **Builds on** `_read_only_review` and the pattern of `memoryEditing`. Nothing new is added.

## Tickets
- f432-01-remove-the-checkpoint-shadow (lead, refactor, as `runner/` is protected): D1, D2, D3
- f432-02-ask-the-lead-one-quote-one-close (developer, refactor): D4
- f432-03-plant-box-opens-in-one-test (developer, tests only)
