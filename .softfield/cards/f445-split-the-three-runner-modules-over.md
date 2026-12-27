# Milestone F445: Split the runner's three oversized modules by what each part does

> **State:** done · **Origin:** lead · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f445-split-the-three-runner-modules-over-start`. Report: [`.softfield/reviews/f445-split-the-three-runner-modules-over.md`](../reviews/f445-split-the-three-runner-modules-over.md).
> Planted by the owner on 2026-12-26.

## Notes
Split the three runner modules over the 2,000-line limit (runner/requests.py, runner/loop.py, runner/session.py) by what each part does, as F290 split runner/loop.py: move-only tickets, the tests moving with the code; then take each file off the size check's over_limit list.

1. Now three files, not one: On 26 December: runner/requests.py 3,183 lines, runner/loop.py 2,438, runner/session.py 2,247. The size check doesn't hold them until they are split and off the list.

## Plan (lead, 2026-12-26)
- **Why now:** the size check skips these three files while they are listed, and they grow fast. In the month since 2026-11-25/26, `runner/loop.py` went from 1,487 lines to 2,478, `runner/session.py` from 1,728 to 2,279, `runner/requests.py` from 2,538 to 3,185. 39 ready tickets list one of them, or its test file, among their files.
- **Eight new modules,** each with its own test file, and part of `runner/loop.py` going to a module that exists (`runner/self_update.py`).
- **Ten lead tickets, one after the other** (`runner/` is protected):
  1. `f445-01-claude-job-own-module`: running one Claude job leaves the session
  2. `f445-02-runs-own-module`: a run's opening, stops and end leave the session
  3. `f445-03-pick-own-module`: which ticket goes next leaves the scheduler
  4. `f445-04-factory-plan-own-module`: the factory's plan (the Queue page's list) leaves the scheduler
  5. `f445-05-live-update-moves-to-self-update`: how Softfield follows its own main leaves the scheduler
  6. `f445-06-replan-before-the-requests`: the four moves left checked against what was built (ADR 16 item 7)
  7. `f445-07-threads-own-module`: the messages and the state of a card's thread leave the requests
  8. `f445-08-board-own-module`: the board's order and the fast lane's mark leave the requests
  9. `f445-09-approvals-own-module`: approving a plan or an ADR, and merges, leave the requests
  10. `f445-10-planting-own-module`: planting, removing and splitting a card leave the requests
- **Cost, from F290's nine tickets:** $26.89 and 136 minutes of jobs, the first move alone $10.76. This card is about the same size.
- **No mock-up:** nothing on screen changes.

## Decisions
- **D1: the modules, flat in `runner/`.** Imports go down each list only:
  ```
  runner/
    loop.py          the scheduler: work_queue, run_queued, project_round, run_projects, the owner's
                     hold, the idle line, Run this now's pick, a ticket file's moves   (about 1,500)
    factory_plan.py  factory_plan, store_plan, the dry run, print_plan                 (about 550)
    pick.py          choose_ticket, held_developers, the lane's readings, the last
                     resort's pick, _dispatch_tickets                                  (about 330)
    ..._job.py, waits.py    as they are
    runs.py          a run's life: open_session, the heartbeat, the owner's skip, pause and
                     Run this now stopping a job, the recovery, close_session          (about 650)
    claude_job.py    call_claude, parking it, the login item, its prompts and notes    (about 500)
    session.py       Session, the clock, job records, the queue's rows, the switches   (about 1,200)

    requests.py      each request read, applied and answered; the small kinds          (about 1,150)
    planting.py      plant, the clean-ups' gathering, the missed steps, drop, split    (about 400)
    approvals.py     approve_plan, accept_adr, merges, the plan branch's checks        (about 1,000)
    board.py         the board's order, the old numbers' move, the fast lane's mark    (about 430)
    threads.py       a thread's messages, archive, star, its proposals' state          (about 320)
  ```
  Landed after the first five (f445-06): `claude_job` 562, `runs` 670, `pick` 353, `factory_plan` 570, `self_update` 282; `loop` 1,481 and `session` 1,125, `requests` still 3,187.
  `runner/self_update.py` takes `update_live` and the restart (about 270 with its own). `runs` sits above `claude_job` (`close_session` asks for the narrative) and beside the jobs: no job module imports it. The full order: `requests` family → `loop` → `factory_plan` → `pick` → the `_job` modules → `rating_store` → `waits` → `claude_job` → `session`. `runs` is imported by `loop`, `runner/milestone.py`, `runner/bench.py`, `runner/cli.py` and `requests`.
- **D2: move only,** as F290 D2: no behaviour, name, signature, prompt or test body changes. A test changes only its imports and `monkeypatch` targets, or moves file. Comments and docstrings move with their code; a name they give by its module (``session.call_claude``) takes the new module.
- **D3: a helper two modules use goes to the lowest one that uses it,** and the higher ones import it. The old module keeps no alias for a name it doesn't use itself. One exception: the request kinds (`PLANT`, `APPROVE_PLAN`, …) stay named in `runner/requests.py`, where the dashboard reads them; a kind a lower module needs is defined there or in `runner/planner.py` and named again in `runner/requests.py`, as `PLAN_MESSAGE` is.
- **D4: one patch reaches every caller** (F290 D5): a name the tests patch is reached through its module (`claude_job.call_claude()`, `session.now()`), and patched there. A name `runner/loop.py` from-imports and calls itself (`open_session`, `close_session`, `store_plan`, `run_task`) stays patched on `loop`.
- **D5: a test goes with the code it is about,** ⚑ wider than F290 D6, which kept every test that goes through `work_queue` in `tests/runner/test_loop.py`: a test in `tests/runner/test_requests.py` that sends one kind of request goes to the test file of the module that applies that kind, although it calls `apply_requests`. A test about the order of requests, or of several kinds, stays. Tests that drive the scheduler stay in `tests/runner/test_loop.py`. Helpers more than one file uses go to `tests/runner/conftest.py` when they are fixtures, else stay and are imported.
- **D6: imports inside functions move, never grow.** One that still hides a cycle moves with its function, and its count in `[checks.imports_in_functions]` moves to the new file's line; the table's total never rises. One that no longer needs to be there goes to the top.
- **D7: a file leaves `over_limit` in the ticket that brings it under,** since the check fails otherwise: `runner/session.py` in f445-01, `runner/loop.py` in f445-04 (or 03, if it lands under), `runner/requests.py` in f445-09, `tests/runner/test_requests.py` when it passes under 4,000. No new file is ever listed.
- **D8: each move points what it breaks** (F290 D7): a ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, `AGENTS.md`, `.softfield/developer.md` and `runner/instructions/*.md` that name a moved `def`, `class` or test beside the old file name the new one, in the same commit. ADRs, card docs and done tickets keep their history.
- **D9: sizes to land:** targets, measured at the end, not conditions: no new module over 1,100 lines, and the three old ones at most 1,600, so the 2,000 limit is months away at last month's growth rather than weeks.
- **Builds on** the size and imports checks (ADR 55) and F290's modules. **Makes removable:** the three files' lines in `over_limit` (and `tests/runner/test_requests.py`'s), and two imports inside functions (`runner/planner_job.py`'s of the loop, `runner/session.py`'s of the report).

## What was checked (2026-12-26)
- **`runner/session.py`:** `call_claude`, `_park` and the login item call down only. `close_session` calls `call_claude` and `open_session` calls `_recover`, so both go up to `runner/runs.py`. Shared with the base, so they stay: `_end_in_flight`, `to_main` (two job modules call it), `_free_branch`, `SKIPPED_CAUSE`, `LOOK_EVERY` (`_sleep` reads it), `SUPPORT`, `QUEUED` and the queue's rows, the switches.
- **`runner/loop.py`:** `_named` (Run this now) reads `_project_plan`, and the plan reads `choose_ticket`: with the pick in a module of its own, neither imports the loop. `_dispatch_tickets` is also read by `work_stands` in `runner/planner_job.py`, which can then import it at the top.
- **`runner/requests.py`:** `runner/milestone.py` imports the loop, and the approvals and the board read `milestone.card`, so the loop's, the planner job's and the waits' imports of the requests inside functions stay. Removing those cycles is F447, Remove the imports of our own modules that sit inside functions.
- **Approvals alone** (970 lines) would leave `runner/requests.py` at about 2,200, so the threads and the board go too; planting is what keeps it from being back at the limit within weeks (it grew about 650 lines last month).
- **Not here:** `tests/runner/test_loop.py` (11,252 lines) stays over its limit after this: F446, Split the six test files over the 4,000-line limit, takes it, best after this card.

## Replan (f445-06)
Checked against the first five commits and `runner/requests.py` as it stands (3,187 lines; `tests/runner/test_requests.py` 5,873). Since the plan only f445-02 and f445-03 changed `runner/requests.py`, and only its imports and their call sites. Every `def` and `class` the four tickets name is there. The estimates hold: threads about 290 lines, board 410, approvals 970, planting 370, leaving about 1,150 (D1). Every `max_diff` is over twice what moves. No Decision changed.
- **f445-07 (threads):** changed. `factory_dashboard/requests.py` dropped (it imports no moved name; only `planning.py`, `thread_proposals.py` and `thread_since.py` do); `tests/factory_dashboard/test_proposal.py` added (a comment names `requests._send_back`); f447-05 lists `_SWITCHED` among what it takes from the requests, so D8 covers that constant too. No moved function calls one that stays.
- **f445-08 (board):** unchanged.
- **f445-09 (approvals):** changed. `tests/runner/test_order.py` (`requests._outside`, `_OUTSIDE`), the four dashboard tests that import `BUILT`, `runner/planner.py` (a comment names `requests._drafts`) and `runner/notify.py` (names the module of `SETUP_STOPPED`'s kind) added; it imports `runner/planner_job.py` too (`catch_up_plan`); `FIRST`, a string defined in the requests, is defined in approvals and named again there (D3); `_has_branch` isn't moved, being a copy of the one in `runner/session.py`, which its callers import instead.
- **f445-10 (planting):** changed. `_PROPOSAL_ID_RE` added to what moves (`_seed` reads it, and `_reject`, which stays, imports it: D3); the missed steps' tests stay in `tests/runner/test_runs.py`, where they drive `open_session`: `tests/runner/test_requests.py` has none.

## As built
Lines after the ten moves, against D1's estimates and D9's targets.

| module | lines | D1 about |
|---|---|---|
| `runner/factory_plan.py` | 570 | 550 |
| `runner/pick.py` | 353 | 330 |
| `runner/runs.py` | 670 | 650 |
| `runner/claude_job.py` | 562 | 500 |
| `runner/planting.py` | 398 | 400 |
| `runner/approvals.py` | 1,019 | 1,000 |
| `runner/board.py` | 443 | 430 |
| `runner/threads.py` | 308 | 320 |

- **The three old files:** `runner/loop.py` 1,481 (from 2,438), `runner/requests.py` 1,141 (from 3,183), `runner/session.py` 1,125 (from 2,247). `runner/self_update.py`, which took the live update, is 282.
- **D9 is met:** no new module is over 1,100 lines, and none of the three old ones is over 1,600.
- **Off `over_limit`:** all three, and `tests/runner/test_requests.py` (2,803 lines). `tests/runner/test_loop.py` stays for F446.
