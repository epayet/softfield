# Milestone F447: Remove the import cycles between our own modules

> **State:** done · **Origin:** lead · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f447-remove-the-imports-of-our-own-start`. Report: [`.softfield/reviews/f447-remove-the-imports-of-our-own.md`](../reviews/f447-remove-the-imports-of-our-own.md).
> Planted by the owner on 2026-12-26.

## Notes
Remove the imports of our own modules that sit inside functions (about 80 in runner/ and factory_dashboard/, many of them runner.milestone): move the shared code down to a module both sides can import, one move-only ticket per cycle, and lower each file's allowance in [checks.imports_in_functions] as its imports go.

1. Empties the allowance list: Starts with runner.milestone, the biggest cycle. The 'imports this module' comments go with their imports.

## Plan (lead, 2026-12-26)
- **Today:** `[checks.imports_in_functions]` allows 78 imports, 38 in `runner/` and 40 in `factory_dashboard/`. At the end it allows 2, both on purpose: `runner/cli.py` and `runner/look.py` load the dashboard's app only for the command that needs it.
- **After F445 and F446:** F445, Split the runner's three oversized modules, moves many of the runner's functions that hold these imports and removes 2 of the 78 itself; F446, Split the oversized test files, moves the dashboard's meters, away rows and blocked tickets. Neither is approved yet.
- **Fourteen lead tickets, one after the other** (each lowers a count in `.softfield/project.toml`, which is protected). In brackets, the imports each removes:
  1. `f447-01-replan-after-the-splits`: the runner's five moves checked against what F445 built
  2. `f447-02-small-cycles` (15): constants and small functions go down; imports that hide nothing go to the top
  3. `f447-03-card-docs-own-module` (11): reading a card's doc leaves the milestone module
  4. `f447-04-due-reviews-own-module` (6): which reviews are due leaves it too
  5. `f447-05-requests-below-the-scheduler` (5): the switches and a ticket file's moves get their own modules
  6. `f447-06-ticket-checks-own-module` (1): what the lead's and the developers' jobs share
  7. `f447-07-replan-before-the-dashboard`: the dashboard's seven moves checked against F446 and the runner's half
  8. `f447-08-field-own-module` (5): the field's rows, read by the map, the board and the runner
  9. `f447-09-plates-own-module` (2): the idea and memory plates
  10. `f447-10-web-own-module` (0): what every page needs of the web leaves the app; the next four rest on it
  11. `f447-11-reports-page-own-module` (6)
  12. `f447-12-board-and-map-pages` (3)
  13. `f447-13-overview-and-planning-pages` (14)
  14. `f447-14-bar-own-module` (6): the top bar, the Projects page, and the app at the top of it all
- **Sum:** 74 here, 2 in F445, 2 kept.
- **Cost, from past moves:** F290's nine tickets cost $26.89 (one alone $10.76), F143's five $4.65. Fourteen tickets: about $20 to $40 and three hours of jobs.
- **It can stop halfway:** after ticket 6 the runner's modules import one way but for one import, and nothing is left half-moved.
- **No mock-up:** nothing on screen changes.

## Decisions
- **D1: the runner's new modules.** Each imports only what is below it:
  ```
  runner/
    milestone.py       running a milestone and its review, only                 (above the loop)
    loop.py            imports the requests at its top
    requests.py and F445's planting, approvals, board, threads       (they stop importing the loop)
    developer_job.py   imports lead_job.py at its top
    lead_job.py
    ticket_checks.py   NEW: a ticket's checks run and judged, a red main, a block
    waits.py
    switches.py        NEW: the owner's switches and pauses taken from their requests
    session.py
    due_reviews.py     NEW: which reviews and new rounds are due, a wrong stop forgotten
    ticket_moves.py    NEW: a ticket's file to ready/ or later/, its kept branch
    card_docs.py       NEW: a card's header, title and sections, its sign-off, its tickets' footers
    gates.py, gitops.py, tasks.py, config.py, agents.py
  ```
- **D2: the dashboard reads below, pages above.** A module that counts or reads never imports one that draws a page. The routes and what only they use move to a `_page` module; the reader keeps its name, since most callers and tests want the reader:
  A module imports only from the lines below its own, the pages also from each other.
  ```
  factory_dashboard/
    app.py             create_app, serve: imports every page at its top
    overview_page, planning_page, board_page, line_page, projects_page, reports_page    NEW pages
    agents, bench, card, history, jobs, memory, milestones, proposal, queue, requests,
    runs, stacks_routes, thread, tickets                                      pages, as they are
    bar.py             NEW: the top bar's status and `render`, which puts it on every page
    projects.py
    planning.py
    thread_since.py
    thread_proposals.py
    thread_messages.py, sheet.py
    line.py, merges.py, blocked.py
    board.py, coming.py
    overview.py
    plates.py (NEW: an idea's and a memory line's plate), eligibility.py, dev_work.py,
    away.py, meters.py, reports.py
    web.py             NEW: Db, Now, Project, the templates and their filters
    queries.py, markup.py, compare.py, machine.py, field.py (NEW: planted, ripe, stash),
    __init__.py (empty)
  ```
  Two names in types only, under `TYPE_CHECKING`, point up: `overview.py`'s `notices` names
  `coming.DeskItem`, and `sheet.py`'s `gists` names two of `card.py`'s classes.
- **D3: move only,** as F290 D2: no behaviour, name, signature, prompt, template, address or test body changes. A test changes only its imports and `monkeypatch` targets, or moves file. Comments and docstrings move with their code, less the words that explain an import inside a function.
- **D4: a cycle is fixed by moving code down** (ADR 55 item 7), never by handing a function in, by `importlib` or by a copy. The old module keeps no alias for a name it doesn't use itself.
- **D5: a test goes with the code it is about.** A test that opens a page to see what a reader counted stays in the reader's file; one that calls a moved function goes to the new module's file.
- **D6: one patch reaches every caller** (F290 D5): a name the tests patch is reached through its module and patched there.
- **D7: the count goes down in the ticket that removes the import,** since the check fails otherwise; a file at 0 leaves the table. No count ever rises, except where a function that still holds one moves file.
- **D8: each move points what it breaks** (F290 D7): a ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, `AGENTS.md`, `.softfield/developer.md` and `runner/instructions/` that name a moved `def`, `class` or test beside its old file name the new one, in the same commit. ADRs, card docs and done tickets keep their history.
- **Builds on** the `imports` check (ADR 55 items 4 and 5) and F445's and F446's modules. **Makes removable:** 20 of the 22 lines of `[checks.imports_in_functions]`, the `imports this module` comments, and the `TYPE_CHECKING` imports between pages that hid the same cycles.

## What was checked (2026-12-26)
- **`runner/milestone.py` is three things:** reading card docs (no dependency above git and the tickets), finding due reviews (the state and the review's findings), and running a review. Only the third needs the loop, and nobody below imports it. So 17 imports go with two moves.
- **The requests import the loop for three small functions only** (`move_to_ready`, `set_aside`, `keep_blocked_work`), once F445 has moved the pick. They also reach it through `runner/owner.py`, which imports the milestone module for four names that go down in ticket 3.
- **Planner job and approvals call each other:** `auto_merge` one way, `catch_up_plan` the other. The second goes to the approvals.
- **Some comments are out of date:** `runner/config.py` imports only `runner/metrics.py` and `runner/agents.py`, neither of which imports the runner, so once `is_local` leaves the local model's module, git and the tickets can import it at the top. Five imports in the dashboard and three in `runner/look.py` hide no cycle at all.
- **FastAPI is loaded by every runner command today,** against what `runner/cli.py`'s comment says: `runner/prompts.py` imports `factory_dashboard/reports.py`, which imports the app. Ticket 11 ends that: the reports' reader then imports no web module.
- **The dashboard's knot is `render`:** every page imports it from the app, and it draws the top bar, which needs the desk, the floor and the running jobs, whose modules hold pages too. Moving the routes out (about 45 to 300 lines a page) is smaller than moving the readers.
- **Ruled out:** handing the top bar's function to `render` at start-up: fewer moves, but it hides the import where the check can't see it. A folder of pages: a second place to look, and `layout` maps one test folder to one code folder.
- **Never blocked yet:** the check has run since 2026-12-26 00:55, and no job has failed on it. The gain is in what comes next: page tickets are the likeliest to trip it (ADR 55, Consequences).
- **Ready tickets that name a file moved here:** 41 name one of ten dashboard files, 48 one of nine runner files (some name both). D8 corrects them.

## Replan (f447-01)
Checked against `runner/` after F445's ten moves. Docs and tickets only; no Decision changed. Every `def` the five Contexts name is in the file they say, but for `_auto_merge`, which is in the planner job.

**The 36 imports of our own inside functions in `runner/`,** by ticket (imports under `TYPE_CHECKING` aren't counted):
- **f447-02 (10):** `config` (local model), `gitops` 2, `tasks` 3, `developer_job` (review job), `look` 3 (queries).
- **f447-03 (11):** `review_job` 5, `planner_job` 2, `pick` 2, `session`, `setup`.
- **f447-04 (6):** `factory_plan`, `loop`, `pick`, `review_job` 2, `runs` (milestone).
- **f447-05 (5):** `loop` 2, `planner_job` (approvals), `waits`, `runs` (planting).
- **f447-06 (1):** `developer_job` (lead job).
- **f447-08 (1):** `planner_job` (the dashboard's field).
- **Kept on purpose (2):** `cli`, `look` (the dashboard's app).

**F445's request modules:** `approvals` imports the loop (`keep_blocked_work`) and the planner job (`catch_up_plan`), and `requests` imports the loop (`move_to_ready`, `set_aside`, `keep_blocked_work`), the planner job (`REPORT_ITEM`) and `runs` (kinds and skips). `planting`, `board` and `threads` import none of the three. So ticket 5's moves are enough.

- **f447-02 (small cycles):** changed. `bench.py`, `pick.py`, `router.py` and `waits.py` added: they import `is_local` too.
- **f447-03 (card docs):** changed. `approvals.py`, `board.py` and `planting.py` added (they use `milestone.card` and its neighbours), with five test files that read a card through it.
- **f447-04 (due reviews):** changed. `tests/runner/test_requests.py` added (it calls `milestone.due_reviews`).
- **f447-05 (requests below the scheduler):** changed. `catch_up_plan` calls `both_added`, and `_commits` reads `_COMMITS` and `_APPROVALS`: all go down with them (D4). `_auto_merge` is the planner job's. `test_approvals.py` and `test_board.py` added.
- **f447-06 (ticket checks):** changed. `merge_ticket` (the lead's tenth name) and `waiting_behind` (`block` calls it) added to what moves; `approvals.py`, `factory_plan.py` and three test files added.

## Replan (f447-07)
Checked against `factory_dashboard/` after F446 and the runner's half. Docs and tickets only; D2 redrawn with every module, no other Decision changed. Nothing `runner/prompts.py` or `runner/planner_job.py` import from the dashboard (`queries.py`, `reports.py`, later `field.py`) leads back to them. No target file passes 1,800 lines, and no move takes a test file past 3,600 (`tests/factory_dashboard/test_line.py` is over already, and only shrinks).

**The 36 imports of our own inside functions left,** by ticket (imports under `TYPE_CHECKING` aren't counted):
- **f447-08 (5):** `app` (`_config`, `DEVELOPER_ROLES`), `board` (`_repo`), `jobs` (`_repo`), `meters` (`_config`), `planner_job` (`_project_field`).
- **f447-09 (2):** `markup` 2.
- **f447-11 (6):** `reports` 6.
- **f447-12 (3):** `board` 2 (map, desk), `line` (board).
- **f447-13 (14):** `overview` 13, `planning` (`card_since_review`).
- **f447-14 (6):** `app` 4 (the pages; `machine`, `overview`, `queries`; the desk; `setup_strip`), `projects` 2.
- **Kept on purpose (2):** `runner/cli.py`, `runner/look.py`.

- **f447-08 (field):** changed. `def _failed_gate` calls `def _parse_gates`, which goes with it; `meters.py` leaves the table too; only `queue._config` is patched, not `line._config`.
- **f447-09 (plates):** changed. `reports.py` can't import `plates.py` at its top yet (a cycle through `runner/prompts.py`), and its count must not rise.
- **f447-10 (web):** changed. `_AGENT_TOKENS` and `_static_cache` move with what reads them.
- **f447-11 (reports page):** changed. "`reports.py` is off the table" instead of a count that depends on f447-09.
- **f447-12 (board and map pages):** changed. `test_board.py` patches `planning.desk` too.
- **f447-13 (overview and planning pages):** changed. `def pause_words` calls `def factory_status`, so it goes to the page; left below, the desk would reach the app, and f447-14 would make a cycle.
- **f447-14 (bar):** changed. `test_base.py` added; `code_version` and `planning.desk` are patched by tests, so they are called through their modules.

## As built
Lines after the last move. `[checks.imports_in_functions]` allowed 78 imports before F445 and this milestone, and allows 2 now, both on purpose: `runner/cli.py` and `runner/look.py`, 1 each.

| new module | lines | holds |
|---|---|---|
| `runner/card_docs.py` | 269 | a card's header, title and sections |
| `runner/due_reviews.py` | 151 | which reviews and new rounds are due |
| `runner/switches.py` | 156 | the owner's switches and pauses |
| `runner/ticket_moves.py` | 57 | a ticket file's moves |
| `runner/ticket_checks.py` | 360 | a ticket's checks, a red main, a block |
| `factory_dashboard/field.py` | 135 | planted, ripe, stash |
| `factory_dashboard/plates.py` | 357 | an idea's and a memory line's plate |
| `factory_dashboard/web.py` | 146 | `Db`, `Now`, `Project`, the templates, the code's version |
| `factory_dashboard/bar.py` | 253 | the top bar's status and `render` |
| `factory_dashboard/reports_page.py` | 663 | the Reports page |
| `factory_dashboard/board_page.py` | 63 | the Board |
| `factory_dashboard/line_page.py` | 294 | the floor map |
| `factory_dashboard/overview_page.py` | 338 | the Overview and its live parts |
| `factory_dashboard/planning_page.py` | 173 | the Planning desk |
| `factory_dashboard/projects_page.py` | 358 | the Project and Projects pages |

- **The old files after the last ticket:** `factory_dashboard/app.py` is 122 lines (from 387) and imports every page at its top; `factory_dashboard/projects.py` is 52 (from 404): the setup's stations and strip, which the bar draws.
- **Two comments reworded:** `factory_dashboard/sheet.py` and `runner/agents.py` keep their imports for types under `TYPE_CHECKING`, and say which module is above instead of "imports this module".
- **Tests:** those that call a moved function are in `tests/factory_dashboard/test_bar.py` and `tests/factory_dashboard/test_projects_page.py`; what a page shows of the bar and of the projects stays in `test_app.py` and `test_projects.py` (D5).
