# Milestone F446: Split the oversized test files by what they test

> **State:** done · **Origin:** lead · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f446-split-the-six-test-files-over-start`. Report: [`.softfield/reviews/f446-split-the-six-test-files-over.md`](../reviews/f446-split-the-six-test-files-over.md).
> Planted by the owner on 2026-12-26.

## Notes
Split the six test files over the 4,000-line limit (test_loop.py and test_requests.py in tests/runner; test_overview.py, test_app.py, test_planning.py and test_board.py in tests/factory_dashboard) along their modules; where one module's tests can't fit in one file, propose how the 'one test file per module' rule should bend.

1. May need a rule change first: test_loop.py (10,935 lines) is big because the tests that drive the scheduler stay with the scheduler.
2. Best after the runner split: Splitting runner/loop.py and runner/requests.py moves part of their tests out too.

## Plan (lead, 2026-12-26)
- **Five files here, not six:** `tests/runner/test_requests.py` (5,873 lines) is brought under by F445, Split the runner's three oversized modules, whose tests move with its code.
- **Most tests have a better home already.** Only `tests/factory_dashboard/test_app.py` needs the rule to bend ([ADR 68](../adr/68-a-test-file-may-be-named-after-a-pages-script.md)): most of it tests the shared page frame, a script and the style sheet, which are no Python module.
- **Thirteen lead tickets, one after the other** (`.softfield/project.toml` and the runner are protected, and each move edits what the one before left):
  1. `f446-01-tests-named-after-scripts`: the check can read a list of module folders; Softfield's setting stays
  2. `f446-02-base-page-tests`: Softfield's setting lists scripts, style sheets and templates (D9), then the top bar, the notifications and the look leave the app's tests
  3. `f446-03-meters-own-module`: Claude's and Copilot's meters leave the Overview, code and tests
  4. `f446-04-away-own-module`: While you were away gets its own module, code and tests
  5. `f446-05-plant-box-tests-to-coming`: the Plant box's tests join the module that draws it
  6. `f446-06-blocked-own-module`: the desk's blocked tickets get their own module, code and tests
  7. `f446-07-developers-view-own-module`: what the developers can work on leaves the board, code and tests; the ordering script gets its tests
  8. `f446-08-replan-before-the-scheduler`: the five moves left checked against what F445 built (ADR 16 item 7)
  9. `f446-09-planner-job-tests`, 10. `f446-10-review-job-tests`, 11. `f446-11-developer-job-tests`, 12. `f446-12-lead-job-tests`, 13. `f446-13-waits-tests`: the scheduler's tests go to the job they are about
- **Tickets 8 to 13 wait for F445's last ticket** (`f445-10-planting-own-module`). Tickets 1 to 7 don't touch the runner's big files and can go before it.
- **Cost, from past moves:** F143's four averaged $1.04 and 14 minutes; F290's seven moves $3.71 and 16 minutes. Thirteen tickets: about $15 to $35 and three hours of jobs.
- **No mock-up:** nothing on screen changes.

## Decisions
- **D1: where each file's tests go** (lines are estimates from today's sections):
  ```
  tests/factory_dashboard/
    test_app.py       6,163 → about 1,500   app.py: the status, the clock's words, serving, the version
      test_base.py          about 2,600     templates/base.html: the top bar, the picker, the menus, the theme switch, Back to top
      test_notify.py        about 1,000     static/notify.js (and static/sw.js, which it registers)
      test_dashboard.py     about 500       static/dashboard.css: tokens, contrast, panels, buttons
      test_card.py          2,374 → 2,750   the Before and after panel, which card.py draws
    test_overview.py  6,430 → about 3,500   overview.py
      test_meters.py        about 1,900     meters.py (new), with the planning page's week window
      test_away.py          about 1,350     away.py (new)
    test_planning.py  4,736 → about 2,900   planning.py: the desk
      test_coming.py        1,662 → 2,300   the Plant box and Coming (F143 D2 meant them for it)
      test_proposal.py      2,079 → 2,200   the review page's key points
      test_blocked.py       about 700       blocked.py (new)
    test_board.py     4,302 → about 3,250   board.py, board.js
      test_dev_work.py      about 650       dev_work.py (new)
      test_order.py         about 400       static/order.js
  tests/runner/
    test_loop.py     11,252 → about 3,000   loop.py: the rounds, the idle line, Run this now, the pause, the star
      test_planner_job.py     463 → 1,700
      test_review_job.py      834 → 1,950
      test_developer_job.py   645 → 2,500
      test_lead_job.py         82 → 1,200
      test_waits.py           161 → 2,000
      (F445's new files take the rest: the pick, the plan, a run's life, following main)
  ```
- **D2: move only,** as F290 D2: no behaviour, name, signature, template or test body changes. A test changes only its imports and `monkeypatch` targets, or moves file. Comments and docstrings move with their code. No test is lost: the suite collects the same number before and after each move.
- **D3: a test goes with the code it is about,** ⚑ replacing F290 D6 and the last part of F445's D5, which keep every test that drives the scheduler in `tests/runner/test_loop.py`: a test that runs the queue to see what one kind of job does goes to that job's file. `tests/runner/test_loop.py` keeps the tests of which project, job or ticket goes next, and of the run standing, holding or stopping.
- **D4: helpers.** One used by several test files goes to its folder's `conftest.py` when it is a fixture; else it stays in the file it is most about and is imported from there. No `helpers` file (the `layout` check refuses it). For the runner's moves (f446-08):
  - `fake_model` and `fake_lead`, with what only they use, go to `tests/runner/conftest.py` in f446-09; `lint_gate` moves with the developer's tests.
  - The plain helpers three or more files use (`_config`, `_rows`, `_run`, `_add_task`, `_plan_message`, `_limited_then`, `_job`, `_claude_at`, `_claude_alone`) stay in `tests/runner/test_loop.py`, as does any other that a test staying there uses.
  - `_on_wednesday` and `_writes_the_report` go to `tests/runner/test_planner_job.py` (f446-09); `_Login` and `_login_items` to `tests/runner/test_claude_job.py` (f446-13).
- **D5: the new modules, imports one way.** `factory_dashboard/meters.py`, `factory_dashboard/away.py`, `factory_dashboard/blocked.py` and `factory_dashboard/dev_work.py` never import the page they came from. The routes stay on their pages. No alias stays behind. An import inside a function moves with its function, its count in `[checks.imports_in_functions]` with it, and the table's total never rises.
- **D6: a file leaves `over_limit` in the ticket that brings it under,** since the check fails otherwise. No file is added to it.
- **D7: each move points what it breaks** (F290 D7): a ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, `AGENTS.md`, `.softfield/developer.md` and `runner/instructions/` that name a moved `def`, `class` or test beside the old file name the new one, in the same commit. ADRs, card docs and done tickets keep their history.
- **D8: the sizes are targets,** measured at the end, not conditions; what each ticket must reach is the limit.
- **D9: the check first, its new setting one ticket later** (2026-12-27). `check-all` and the runner run the released code (`live`) on the branch's own `.softfield/project.toml`, so a setting in a new shape fails in the ticket that teaches the code to read it. `f446-01` changes the code only; `f446-02` changes the setting.
- **Builds on** the `layout` and `size` checks (ADR 55), F143's and F290's moves, F445's modules. **Makes removable:** the five files' lines in `over_limit`; with F445's, the list is empty.

## What was checked (2026-12-26)
- **Sizes and callers:** counted from the files on `plan/f446`. 74 ready tickets name one of these five test files.
- **The check:** `layout_problems` in `runner/gates.py` maps a test folder to one folder and one suffix (`layouts` in `runner/config.py`). `.js` is already used by a test of it (`test_layout_matches_browser_tests_to_js_modules`).
- **Meters:** `factory_dashboard/history.py` and `factory_dashboard/planning.py` import them from the Overview today. `_runner_state` imports `line._config` inside the function, as `factory_dashboard/line.py` imports the Overview: that import moves, it doesn't go.
- **Away:** the counting is in `factory_dashboard/queries.py` (`away` to the end of `away_cards`), its tests in `tests/factory_dashboard/test_overview.py` and one in `tests/factory_dashboard/test_queries.py`. `display_name` sits among them but others use it: it stays.
- **Blocked:** `factory_dashboard/tickets.py` imports `BlockedFacts` and `get_blocked_info` from the desk already.
- **Ruled out:** test files by topic (`test_app_notifications.py`): they fit any module, so nothing would ever be split again (ADR 68).
- **Why `f446-01` was blocked (2026-12-27):** the job (Sonnet, 4 minutes, $0.57) built the whole ticket. Its two test files passed (230 tests) and so did every check but `layout`: the old code read the first two pairs as a folder and a suffix ("no module ['factory_dashboard', '.py']/app['factory_dashboard/static', '.js']"). It undid its work and said why, so its branch holds nothing to keep.
- **The next ticket runs on the new code:** when a job ends, `_new_code` in `runner/self_update.py` moves `live` to main and the runner restarts if its code changed.
- **If F445 changes or is turned down,** tickets 8 to 13 wait on a ticket that never comes: they need a replan.

## Replan (f446-08)
Checked against `tests/runner/test_loop.py` as it stands (10,148 lines, from 11,252) and F445's card doc. Every section and test the five tickets name is there. Docs and tickets only; D4 now says where the helpers go. Sizes are estimates from today's line ranges.
- **f446-09 (planner job):** changed. `test_a_planners_jobs_carry_the_sections_as_their_system_prompt` (under "building on the work") added; the fixtures and the report's two helpers per D4, so the files that import them are added to `files:`. `tests/runner/test_planner_job.py` about 1,850.
- **f446-10 (review job):** changed. Its range ran to the end of "the checkpoint's shadow", which also holds the escalation tests f446-12 takes: it now stops at the last shadow test. Two checkpoint tests under "routing" and one under "A card may use Claude's reserve" added. No test of what a pre-review does is left here: the ones that remain are about when one runs, and stay. `tests/runner/test_review_job.py` about 1,750.
- **f446-11 (developer job):** changed. Tests no ticket named added: those of "the metrics database" and three of "the database's projects and tickets", the interrupted attempts, the warm-up's two, the console's two. `tests/runner/test_developer_job.py` about 2,750.
- **f446-12 (lead job):** changed. Two parked escalations under "A card may use Claude's reserve" added, and its share of the sections f446-11 splits is named. `tests/runner/test_lead_job.py` about 1,250.
- **f446-13 (waits):** changed. The 5-hour window's tests sit under "room to spare", their own header holding helpers only; "Claude alone" runs on into the rounds, the desk and the push, which stay; the expired login goes to `tests/runner/test_claude_job.py`, F445's module for it. `tests/runner/test_waits.py` about 1,250, `tests/runner/test_claude_job.py` about 620.
- **`tests/runner/test_loop.py`:** about 3,550 at the end, against D1's 3,000: under 4,000, so no ticket added. What is left is the scheduler's own, and tests of no job (the session's rows, the pictures, the end-to-end command, the push).

## As built
Lines after the thirteen tickets (2026-12-27), against D1's estimates.

| test file | lines | D1 about |
|---|---|---|
| `tests/factory_dashboard/test_app.py` | 862 | 1,500 |
| `tests/factory_dashboard/test_base.py` | 2,921 | 2,600 |
| `tests/factory_dashboard/test_notify.py` | 1,041 | 1,000 |
| `tests/factory_dashboard/test_dashboard.py` | 569 | 500 |
| `tests/factory_dashboard/test_card.py` | 2,376 | 2,750 |
| `tests/factory_dashboard/test_overview.py` | 3,455 | 3,500 |
| `tests/factory_dashboard/test_meters.py` | 1,959 | 1,900 |
| `tests/factory_dashboard/test_away.py` | 1,409 | 1,350 |
| `tests/factory_dashboard/test_planning.py` | 2,639 | 2,900 |
| `tests/factory_dashboard/test_coming.py` | 2,561 | 2,300 |
| `tests/factory_dashboard/test_proposal.py` | 2,521 | 2,200 |
| `tests/factory_dashboard/test_blocked.py` | 699 | 700 |
| `tests/factory_dashboard/test_board.py` | 3,413 | 3,250 |
| `tests/factory_dashboard/test_dev_work.py` | 669 | 650 |
| `tests/factory_dashboard/test_order.py` | 219 | 400 |
| `tests/runner/test_loop.py` | 3,763 | 3,000 |
| `tests/runner/test_planner_job.py` | 1,804 | 1,700 |
| `tests/runner/test_review_job.py` | 1,713 | 1,950 |
| `tests/runner/test_developer_job.py` | 2,512 | 2,500 |
| `tests/runner/test_lead_job.py` | 1,168 | 1,200 |
| `tests/runner/test_waits.py` | 1,068 | 2,000 |
| `tests/runner/test_claude_job.py` (F445's, not in D1) | 837 | |

- **`over_limit` is gone** from `.softfield/project.toml`: no file is over its limit.
- **`tests/runner/test_loop.py` has 237 lines to spare** after one more move (`f446-15-room-in-the-loop-tests`; the thirteen left 65, not the 450 the Replan expected). That move took seven tests about other modules to `tests/runner/test_gates.py`, `tests/runner/test_runs.py`, `tests/runner/test_developer_job.py` and `tests/runner/test_lead_job.py`, whose lines above are from before it.
- **f446-13:** parking a job at a limit went to `tests/runner/test_claude_job.py` with the expired login (F445's module for both). `_lead_docs`, `_headings`, `OWNER_MD` and `ROLE_SECTIONS` went there too, from `tests/runner/test_lead_job.py`: they are about the brief `runner/claude_job.py` gives a job, and the two test files would have imported each other. `_with_sonnet`, `_claude_developer`, `_alone`, `_card_ticket`, `_marked`, `LINE_47` and `REAL_FRESH_READING` went to `tests/runner/test_waits.py`.
