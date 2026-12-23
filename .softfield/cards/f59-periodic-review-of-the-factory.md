# Milestone F59: A weekly report page: the factory's numbers over time and the lead's read

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f59-periodic-review-of-the-factory-start`. Report: [`.softfield/reviews/f59-periodic-review-of-the-factory.md`](../reviews/f59-periodic-review-of-the-factory.md).
> Planted by the owner on 2026-10-08.

## Notes
(none)

On the thread, 2026-10-23: "I want a report page where I can read and browse previous reports. I'd say weekly, it could be a weekly task by the runner then the tokens are freshly back. I'm thinking something similar to /insights in principle but tailored to this factory. We can talk about what to put on there. Graphs over time would be nice. Jobs done by which agents, time spent, success rate, suggestions for improvement. It should have a global view and a per project view. I want to see how helpful the local agents are. Number of milestones done, where the tokens are being spent, give me more. Can start simple and add more later."

## What we know (2026-10-26)
- Every number the owner asks for is already in the metrics database: `jobs` (role, agent, outcome, started, ended, `cost_usd`), `milestones` (`ended`, `state`), `tickets`, `usage_events`, `runs.project_id`. Savings come from `queries.savings` (`factory_dashboard/queries.py`).
- The week of 19 Oct, the whole factory: 22 milestones done, 122 tickets merged, $305 of Claude (planner replies $150 = 49%, lead tickets $77, reviews $58), the local developer passed 80 of 104 attempts (77%; 36% the week before), 4 timeouts (14 before).
- Claude's seven-day allowance resets on Mondays, 16:00 UTC (`usage_events`, `seven_day`).
- The nearest page today is Agents: totals since the start, one project, no weeks.
- Charts already exist: `data-chart` plus a JSON script, drawn by `factory_dashboard/static/charts.js` (`milestones.html`).
- F132 (The overview shows the whole factory) makes Jobs, Runs and Timeline factory-wide (its D2) and gives `overview.every_project` (D4) and the project plate (D3).
- Related, not repeats: F167 (Is the split between local developers and the lead smart and cheap?) was answered on its thread on 21 Oct; the report answers it again each week. F150 (removed) asked that the factory report review the timeouts: it is a tile. F164 (Plant a review's ideas straight from the review) makes quoted ideas plantable.

## Outcome
A Reports tab where the owner reads one report per week, for the whole factory or one project: the week's numbers and graphs over time, computed from the metrics database whenever the page opens, and the lead's written read with ideas, written once a week by a runner job after Claude's seven-day allowance comes back.

## Done when
- Reports, after Timeline, opens on the newest week; the strip lists every week since 30 Sep, "This week" first
- the week of 19 Oct shows, for the whole factory: 22 milestones done, 122 tickets merged, $305 of Claude, the local developer at 77% (80 of 104), 4 timeouts, each beside the week before
- choosing travel-companion shows its numbers only (8 milestones, $115, 88%)
- the four graphs show every week; "Where Claude's dollars went" puts planner replies first for 19 Oct
- after the first Monday reset once it is built, the runner's first pick writes the week just ended (`.softfield/reports/<that Monday>.md`), once, and the page shows its read with its ideas
- a week with no written read says "numbers only" and shows its numbers

## Decisions
- **D1. Numbers are computed, words are written.** The page computes every number from the database each time it opens; no number is stored, and no number comes from Claude's words. So every past week shows from the first day, numbers can't drift from the data, and a new section later shows for old weeks too. Only the read is written, once a week.
- **D2. A week** is Monday 00:00 to the next Monday 00:00 in the machine's local time, named by its Monday ("Week of 19 Oct"). A job counts in the week its `started` falls in; a milestone in the week of its `ended`.
- **D3. The numbers, one function.** `factory_dashboard/reports.py`: `week(conn, projects: list[str], monday: date) -> Week` and `weeks(conn, projects) -> list[date]` (every Monday from the first job's week to this one, newest first). `projects` is `overview.every_project(conn, project)` for the whole factory, or `[name]`. `Week` holds, for that week and the one before it: milestones done; tickets merged (a `passed` job of role developer, last-attempt or lead-ticket, by agent); Claude's dollars by role; hours by agent (`ended - started`); developer attempts and passed, by agent; timeouts; escalations; savings (`queries.savings` summed over the milestones ended that week); plus the series for the graphs over every week (`series(conn, projects) -> list[Week]`, oldest first). The page and the weekly job both read it, so the words and the page agree.
- **D4. The page.** `/reports` and `/reports/<monday>` (`2026-10-19`), in `factory_dashboard/reports.py` with `templates/reports.html`; a tab after Timeline. Factory-wide as F132 D2 says, with its own scope switch "Whole factory · <each project>" (`?scope=travel-companion`). Order: the week strip, The week in numbers (tiles, each with the week before), The lead's read, the four graphs, Who did what. Graphs through `charts.js` with the existing tokens: dollars `--opus`, the local developer `--qwen`; no new colour. Mock-up: `.softfield/cards/f59-mockup/reports.html`.
- **D5. The written report is a file in the repo.** `.softfield/reports/<monday>.md` in the factory's own project (the registered project whose repo holds `runner/loop.py`, as F164 D2), one per week for every project: `## The whole factory`, then `## <project>` for each project with jobs that week. The page shows the scope's section. The runner commits it, as it does a card. Tool-neutral, in git, readable by another frontier.
- **D6. The weekly job.** Role `report`, on the agent `[roles] report` names, else the first that `[roles] review` names (Opus today). The runner queues it at the first pick after Claude's seven-day window has reset (a `usage_events` reading whose `resets_at` moved past the Monday) when the week before has no file, once; under the reserve, as a planner job is. Its brief, `prompts.REPORT` in `runner/prompts.py`, carries D3's numbers for each scope as text; it may read the database with `softfield look sql`, the week's milestone reviews, and blocked tickets, and writes only its file (`Edit(.softfield/reports/*)`). What it writes: what changed and whether it is good, with the numbers it rests on; what went wrong (timeouts, blocks, escalations) and why; then ideas.
- **D7. Ideas are quoted lines,** one sentence each under "Ideas for the factory" or "Ideas for <project>", as F164 D1: so F164's plates can plant them (ticket 04). Until then they show as quotes.
- **D8. No desk item.** A report asks nothing of the owner, so it never shows in Needs you or the notices. *Replaced by D14 (owner, 2026-12-15).*
- **D9. Who builds.** 01 developer (Python and its tests, `queries.savings` is the example); 02 lead (a new page with four graphs and the theme; template work cost developers hours in F19 and F28); 03 lead (`runner/` and `runner/prompts.py` are protected; test-first); 04 developer, stretch, after F164's plates.

## Second round (owner, 2026-12-15)
The owner's notes after using the page: "read written" makes no sense; a horizontal strip doesn't scale; a new report should show in Needs you until looked at, with a notification; the numbers should have graphs close by, in the same order; the page is too slow; "The lead's read" is a poor title and a text blob; a brief list of what each project shipped and signed off; Who did what sortable; the week's split of work by project. Mock-up: `.softfield/cards/f59-mockup/reports-v2.html`.

- **D10. Fast, still computed.** D1 holds: no stored number, no table. The likely cause, read in the code but not yet timed: every job is read about 27 times per page (each week, and the week before it, reads them all again, plus savings per milestone and the presses per week); one read of jobs, milestones and presses per page, bucketed by week, gives the same `Week`s. Measured before and after in f59-06; only if one pass is still slow does a cache of finished weeks come up, as its own decision.
- **D11. A select box for the week,** with previous and next either side; "· report" marks a week with a written report. Replaces the strip, its CSS and `NO_READ_TAG`.
- **D12. A line in every tile:** each tile of The week in numbers draws its number over every week (server-side SVG), the shown week marked. Builds on `series`; makes the graphs "How helpful the local developer is" and "Claude's dollars and milestones done" removable, and f59-08 removes them. "Where Claude's dollars went" and "Hours worked" stay: no tile shows them.
- **D13. Each project this week,** after the numbers: `by_project` gives each project's merged tickets, Claude's dollars, agents' hours, share (of tickets merged) and the milestones it signed off (state `done`, ended in the week). The whole factory shows every project; a project's own scope only its signed-off list.
- **D14. A new report is on the desk** (replaces D8): kind `report`, subject the Monday, opened when the report is committed, with the phone's notification ("A weekly report is in", opening `/reports/<monday>`); opening that week's page posts `read_report`, which hides it at once and resolves it at the runner's next pick.
- **D15. The lead's report, short:** the title "The lead's report"; each scope's section is In short (three bullets), What changed and What went wrong (bullets, at most six each), then the ideas and Memory. The page shows In short open and folds the rest. Reports already written show as before.
- **D16. Who did what sorts** by any column, most dollars first by default, in `factory_dashboard/static/reports.js` (made by f59-07).

## Third round (owner, 2026-12-23)
The owner's notes after using the second round: the tiles and their small lines are good at that size, but they can't hover a date or browse the history as on a normal graph, so bigger, detailed graphs lower down; the project choice as a picker too, in the current project order, archived ones clearly marked and not first; the signed-off list should link. Mock-up: `.softfield/cards/f59-mockup/reports-v3.html`.

- **D17. A select box for the project,** like the week's (D11): Whole factory, the active projects in the owner's order, then the archived ones in a group named Archived, each reading "… · archived". Replaces the row of links and its CSS (`.report-scope`), and D4's scope switch.
- **D18. Signed-off lines link** to the card's page, `/milestones/<full key>?project=<its own project>`. `ProjectWeek.signed_off` carries the full key.
- **D19. Week by week:** the tiles stay as they are (D12) and each number also gets a full-size ECharts graph where the two graphs stand, in the tiles' order, two related numbers to a graph, the shown week marked, any week read by hovering or tapping. A tile links to its graph. This reverses the part of D12 that kept history out of the page's lower half: the graphs it removed (`report-pass`, `report-spend`) come back as parts of D19's. Built on `charts` and `TILE_NUMBERS` in `factory_dashboard/reports.py`; no new read of the database (D10). It makes the `weeks` rows in `report-roles` removable: nothing reads them.

### What we found (2026-12-23)
- `every_project` (`factory_dashboard/overview.py`) keeps archived projects. Five of the seven are archived, and three of them (video-game-guide, wardrobe-teller, coaster-ranker) hold places 1 to 3, so they came first on the page. Active: travel-companion (4), softfield (6).
- "Where Claude's dollars went" shows only the chosen week, so it has no history either; only Hours worked does.
- Savings are below zero in 12 of the 14 weeks and at $0.61 at best (week of 7 Dec).
- f179-04 (weekly report, the lead's split; ready) also changes `factory_dashboard/reports.py`, in `Week` and the brief, not on the page.

## As built (f59-06)
- **Timed** with `pytest --durations` on a fixture of the live size (`live_size` in `tests/factory_dashboard/test_reports.py`: 13 projects, 247 ended milestones, 3,808 jobs, 2,460 presses, 13 weeks), `GET /reports`: **2.30 s before, 0.23 s after** (the first request of the run; a second one takes 0.08 s). Before, the page ran 2,674 statements, 1,011 of them on `jobs`.
- **What the timing showed:** a profile put 1.59 s of the 2.7 s in savings: `queries.savings` read the jobs twice per milestone, for every milestone of every week and of the week before it. The 26 full reads of the jobs in `_numbers` took most of the rest. So both went.
- **One pass:** `_every_job` reads every job once per page; `_book` reads milestones, presses, waits and card titles once each, buckets them by `monday_of`, and every `Week` is built from the buckets. `week(conn, projects, monday)` keeps its signature (the weekly job's `report_scopes` calls it) and builds a book of its own. Nothing is stored (D1).
- **Savings:** `queries.savings_by_milestone` gives `savings(conn, project, key)` for many milestones from the jobs already read. Its rules stay in one place: `_milestone_savings` and `_lead_rates` now call the pure `_savings_of` and `_rates_of`, which the batch calls too.
- **Same numbers:** checked once against a copy of the old code, on the four-week fixture and the live-size one, every field of 64 weeks. They are equal, except that sums of dollars and hours can differ in the last float digit (the jobs now come in id order). The test `series` == `week` one by one stays.
- **Reads of `jobs`:** the Reports page's own code now reads them once. The frame every page shares (the top bar, the running lane, through `app.render`) reads them 6 more times. That count doesn't grow with the data and took 0.03 s here, so the test counts the page's reads with the frame left out.

## Before and after
- `/reports`
- `/reports/2026-12-14`
- `/reports/2026-12-07?scope=softfield`
- `/`

## Later (start simple, add more)
Each a section that shows for every past week at once (D1):
- time the owner spent: replies, approvals and how long things waited on the desk (`owner_items` created → resolved; F86, idea: tracking time the human spent on a project)
- planning: replies per card, dollars per approved plan
- cost per merged ticket and per changed line, by agent and by project
- ratings by skill (F80, Developer rating could be more tailored to the type of work)
- Claude's allowance: how much of each seven-day window was used, and when it ran out
- why tickets were blocked, grouped
- disk the runs took (F175, Disk space)

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | reports-week-numbers | developer | 4 | – | D2, D3 |
| 02 | reports-page | lead | 6 | 01, f132-02 | D4, D5, D7 |
| 03 | weekly-report-job | lead | 6 | 01 | D5, D6, D7 |
| 04 | report-ideas-plant (stretch) | developer | 3 | 02, f164-03 | D7 |
| 06 | reports-one-pass | lead | 5 | – | D10 |
| 07 | week-select-box | developer | 3 | 06 | D11 |
| 08 | tiles-with-lines | lead | 5 | 07 | D12 |
| 09 | week-by-project | developer | 4 | 06 | D13 |
| 10 | each-project-panel | lead | 4 | 08, 09 | D13 |
| 11 | new-report-on-the-desk | lead | 5 | – | D14 |
| 12 | shorter-report | lead | 4 | 10 | D15 |
| 13 | who-did-what-sorts | developer | 3 | 12 | D16 |
| 14 | opening-a-report-clears-it | developer | 4 | 11, 13 | D14 |
| 17 | project-select-box | developer | 3 | – | D17 |
| 18 | signed-off-links | developer | 2 | 17 | D18 |
| 19 | week-by-week-graphs | lead | 5 | 18 | D19 |
