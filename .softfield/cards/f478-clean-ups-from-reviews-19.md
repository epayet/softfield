# Milestone F478: Clean-ups from reviews

> **State:** ready · **Origin:** review · **From:** F459 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
- Simpler: `run_planner` and `run_setup` in `runner/planner_job.py` each report what a lead's reply couldn't use, keep its session and store its message with their own copy of the same lines, and F459 changed only one of them; make it one function both call, about 12 lines less. From F459's review.
- Simpler: `factory_dashboard/templates/proposal.html` writes the list "plan, mockup, replan" out six times; set it once at the top of the page from `NOTED_KINDS` in `runner/planner.py`, about 3 lines less and one place to change. From F450's review.
- Simpler: in `tests/factory_dashboard/test_planning.py`, about 30 places open and close the database by hand around one or two writes, which `_write` in the same file already does; use it where it fits, about 60 lines less. From F471's review.

## Expected outcome
Nothing changes on any page. The lead's reply is stored by one function, whether it answers a message or sets a project up. The proposal page asks one place which proposals are approved as a plan. The planning tests write their rows one way.

## Done when
- `run_planner` and `run_setup` report, keep and store the lead's reply through one function (f478-01)
- `factory_dashboard/templates/proposal.html` lists no proposal kinds itself (f478-02)
- `tests/factory_dashboard/test_planning.py` opens the database by hand only in `_write` and in the four helpers that read with it (f478-03)
- all gates pass

## What I found (2026-12-29)
- **The reply:** the copies in `run_planner` and `run_setup` (`runner/planner_job.py`) are the note, what was ignored, the thread's session and the stored message: 17 lines each, equal but for "The planner's" and "The setup's". F459's review already gave the setup the line it lacked, so no bug is left, only the copy.
- **Two things sit between those lines in `run_planner` only:** the merges, before what was ignored is reported, and the card's naming, before the message is stored. Neither reads what the shared lines do.
- **F480, Planning: no guessed times, changes the same lines:** f480-04 adds one function that reads the reply for both jobs and asks again when it is broken. It runs first.
- **No test checks that a planner job's report says what the reply couldn't use;** the setup's has one (`test_a_setups_reply_keeps_its_points_and_says_what_it_could_not_use`).
- **The proposal page:** six conditions list "plan, mockup, replan", two of them kept in `notable` and `refresh`. A seventh, on Reject, lists those and "adr": that is `DRAFTED` in `runner/planner.py`.
- **The planning tests:** besides `_write`, 37 places open the database by hand. 24 write and 13 only read: 9 of those are in six star tests that can use the `db` fixture, and 4 are helpers that return what they read.
- **`metrics.open_db` commits each statement by itself,** so the `conn.commit()` calls in that file do nothing.

## Decisions
- **D1.** One function in `runner/planner_job.py` does the four steps, called after the merges. The card is named after it, so the session report keeps its order. The words on the desk and the notification stay in each job: they differ.
- **D2.** The route passes the page two answers, from `NOTED_KINDS` and from `DRAFTED`; `notable` and `refresh` go from the template.
- **D3.** Every write goes through `_write`, or through a helper that calls it; a test that only reads uses the `db` fixture. The helpers other test files import keep their names and arguments.
- **Builds on** `NOTED_KINDS`, `DRAFTED`, `_write`, `_review_at` and `db`, all there today. What becomes removable goes in the same tickets.

## Ruled out
- `kind in ("plan", "replan")` in `factory_dashboard/proposal.py`, `factory_dashboard/planning.py` and `factory_dashboard/thread_since.py`: another rule (no mock-up in it), and not in the note.
- The conftest's own hand-opened databases: `_write` lives in the test file, and the note is about that file only.

## Tickets
- f478-01-one-way-to-keep-a-reply (lead, difficulty 2, refactor): D1. After f480-04. The lead's because `runner/` is protected
- f478-02-plan-kinds-named-once (developer, difficulty 2, refactor): D2
- f478-03-planning-tests-write-one-way (developer, difficulty 3, tests only): D3
