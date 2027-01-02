# Milestone F440: Say it once on every page, and give the plain table pages the factory look

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f440-let-s-find-opportunities-to-reduce-start`. Report: [`.softfield/reviews/f440-let-s-find-opportunities-to-reduce.md`](../reviews/f440-let-s-find-opportunities-to-reduce.md).
> Planted by the owner on 2026-12-26.

## Expected outcome
Every page says a thing once and leads with what matters: no raw times, no rows about nothing, no line repeated on every row, no panel that only says it is empty. The six plain table pages get the factory look the Overview and the floor already have: a page plate with its real counts, a machine plate per agent, a job's checks drawn as a line of stations.

## Done when
- every time on Jobs, a job, Runs, a run and a project reads like "26 Dec 10:36", in local time
- Jobs leaves out the runner's "is Claude back" checks and Runs leaves out the runs that did nothing, each with one link that says how many and shows them
- a run's page is the run of the project it was opened from, also when two projects' runs started in the same second
- Agents prints no "None", and Claude's per-merge numbers count only the tickets it worked on as a developer
- no row in To sign off repeats "waits for your sign-off", no seed repeats "an idea, not asked about yet", and no ripe card repeats "Read the review and sign off"
- Planning lists the 20 latest archived threads and links to the rest
- a proposal's review page has no sentence on how to read it and no key to the edges, and Memory never says "This file is yours"
- while Claude's week is under its pace, neither the Overview nor Planning writes today's pace; the dashed post on the bar still marks it
- a card on the board with no ticket done still shows its empty bar and "0 of 2 tickets"
- Milestones and a project's page name a card by its short key (F314), never its long one in capitals
- the Tickets page opens on the tickets, with those set aside folded under them
- Jobs, Runs, Agents, Tickets, Milestones and a project's page open with the page plate; Queue and History use the same one
- nothing new blinks, and no new ornament uses a status colour or an agent's colour

## The sweep
Read on 2026-12-26 at 10:44 on the live dashboard, and in the templates. "Now" is planned below; "Leave" says why not.

| Page | Reduce or remove | Cooler | Plan |
|---|---|---|---|
| Every page | the address `127.0.0.1` under the logo; Bench in the menu, last used on 6 Oct | the page plate on the table pages | 02, 15 |
| Overview | each Next in line row prints its ticket's whole goal; today's pace is written twice and drawn once | rows read as crates: one line for what, one for who | 13, 16 |
| Planning | 26 rows say "waits for your sign-off" under a heading that says it; 6 seeds say "an idea, not asked about yet" under the same words; 378 archived rows; "No other reply in line"; the 75% rule | one-line rows, so all 26 fit in about half the height | 10, 11, 16 |
| Board | a four-sentence intro; "The field" and its sentence; each stage's count drawn twice; the same action on all 27 ripe cards | the plots become the board's header, with nothing above them but its name | 12 |
| Queue | the opened row prints its goal, its reason and its wait a second time | the page plate, carrying the three counts the page has today | 14 |
| History | the key to the meters, inside every fold | the page plate | 14 |
| Memory | "This file is yours" (goes) and "Saved on softfield's main" (once), once per file today | nothing: it is a reading page | 14 |
| A proposal's review | the sentence on how to read the points and the key to the edges (missed by the first sweep; owner, 2026-12-27) | nothing yet | 18 |
| Reports | zero-dollar rows in Who did what | already the most themed page | Leave: small |
| Projects | archived projects carry a full app row | nothing yet | Leave: F422 is reworking that row |
| Jobs | times to the microsecond, 12 columns, a column of bare numbers called Link, 474 checks that Claude is back, five boxes that need the exact word | outcome lamps, the agent's colour on each row's edge | 03 |
| A job | captions listing the panel's own fields, two panels that say they are empty | readouts for time, tokens and cost; its checks as a line of stations | 04 |
| Runs | 1,980 of 3,317 runs had no job; Status repeats Verdict | the page plate | 02 |
| Agents | "None", "0.0", unformatted tokens, "Att/merge"; four agents not used since 6 Oct; a table of 13 mostly empty columns | a machine plate per agent at work | 05, 06 |
| Bench | four tickets, no pass | nothing | 15 |
| Tickets | 54 set-aside rows above the list itself | the page plate | 07 |
| Milestones | the long key in capitals; one decimal on every rate | the page plate | 08 |
| A project | every milestone ever, long keys in capitals, no panels | plates and readouts | 09 |
| A card, its thread | the review shown on both | nothing yet | Leave: F261 is reworking it |
| The floor | nothing | the boldest page already | Leave |

## Decisions
- **D1, one page plate.** `factory_dashboard/templates/_partials/page_plate.html` holds one macro, `page_plate(name, numbers=[], note="")`: the page's name as the h1, up to three real counts as (value, words) pairs, an optional short note. It builds on the readouts and tokens already in `dashboard.css`. It makes the first panel's heading on those pages, and `.q-head` and `.h-head`, removable; the tickets below remove them. Overview, Planning and Board don't get it: what runs, waits or is ripe stays first there. At 390 px wide it is at most 72 px high.
- **D2, one short time.** A filter `when` in `factory_dashboard/app.py`, beside `shown`: "26 Dec 10:36", local. Templates stop calling `local` with no form.
- **D3, hidden rows are counted.** A list that leaves rows out says how many and links to the same page with `all=1`. A filter the owner sets on purpose (role = probe) wins over the hiding.
- **D4, a fact true of every row goes in the heading,** once. The rows keep only what differs. This drops the per-card action from the board's ripe cards; the stage's own "Next: you sign off" already says it. The bug cards' "Set aside, won't run until you queue it" stays: F231 is changing it.
- **D5, per-merge numbers.** On Agents, attempts, minutes and tokens per merge count only tickets the agent both attempted as a developer and merged. Tokens a second goes: it mixes cached reading with writing.
- **D6, archived threads.** Twenty show; `archived=all` shows all. It builds on F428's `archived_lists`.
- **D7, a run is found by its project and its name,** the page's project first, then any project, so old links still open.
- **D8, ornament** uses the ink, the rules, the hatch and the hazard stripe. A lamp or an edge in a status or agent colour appears only where it says that status or that agent, with its word beside it.
- **D9, today's pace is drawn, not written** (owner, 2026-12-26). Under the pace, the dashed post and the green stripes on the bar say it; no line and no plate repeats it, on the Overview or on Planning, for Claude's week or Copilot's month. Over the pace the plate keeps its words, the number included, because there it explains why lead tickets wait.
- **D10, a board card keeps its progress** (owner, 2026-12-26): the bar and "0 of 2 tickets" stay on a card with no ticket done.
- **D11, no line explains what the page already shows** (owner, 2026-12-27, from F460). A proposal's review page loses its opening sentence and the key to the edges, on older proposals too: each point carries its tag. Memory loses "This file is yours…" altogether, where the plan had it once per part: the path, "yours" and Edit say it.
- **Settled with the owner** (2026-12-26, "else looks good"): the bold page plate, not the calmer one; Bench off the menu, linked from Agents.

## Tickets
| Ticket | What | Who |
|---|---|---|
| f440-01-short-times | one short time on five pages | developer |
| f440-02-page-plate-on-runs | the page plate, first on Runs; empty runs hidden; the right run opens | lead |
| f440-03-jobs-list | fewer columns, lamps, choices instead of boxes, checks hidden | developer |
| f440-04-job-page | readouts and stations, no empty panels | developer |
| f440-05-agents-numbers | right numbers, plain headings, old agents folded | developer |
| f440-06-agent-machine-plates | a plate per agent at work | lead |
| f440-07-tickets-list-first | the list first, set aside folded under it | developer |
| f440-08-milestones-short-keys | short keys, whole percents | developer |
| f440-09-project-page-plates | panels, latest ten milestones | developer |
| f440-10-desk-says-it-once | the desk's rows and tiles | developer |
| f440-11-archived-latest-twenty | twenty archived threads, then a link | developer |
| f440-12-board-says-it-once | the board's intro, counts and repeated lines | developer |
| f440-13-overview-one-line-each | Next in line, one line for the goal | developer |
| f440-14-queue-history-memory | repeated lines on three pages; the page plate on two | lead |
| f440-15-bench-off-the-menu | Bench linked from Agents, the address off the logo | lead |
| f440-16-pace-is-drawn-not-written | today's pace off the Overview's and Planning's words | developer |
| f440-17-fix-short-times-tests | a checkpoint's finding on 01's tests | developer |
| f440-18-review-page-no-key | the review page's opening sentence and colour key go | developer |
| f440-19 to f440-38 | checkpoints' findings on the tickets above | both |
| f440-39-next-in-line-tests-move | Next in line's tests move to the page's own test file; nothing else changes | lead |
| f440-28-fix-overview-one-line-each-tests | after 39: the goal starts under the ticket's name, held by tests that measure it | developer |

## Replan of 2026-12-29: f440-28 blocked on a file's size
- **Why:** `tests/factory_dashboard/test_overview.py` had 3,573 lines before f440-38, which added 389 (3,962). f440-28 added 76: 4,038, over `max_test_lines` (4,000). Its attempt failed the size check only; the later checks never ran.
- **The split:** about 930 lines, Next in line's tests, go to `tests/factory_dashboard/test_overview_page.py` (132 lines), the test file of the module that draws the panel. Not to `tests/factory_dashboard/test_queue.py`: it has a `section` of its own, so calls would need editing. The priority test and its fixture stay, because f463-01 names that test in its old file.
- **Found on the way:** f440-38 merged without meeting its own Done when. `.belt .goal` has `grid-column: 1 / -1`, so the goal starts under the row's number, where the mock-up has it under the ticket's name; its tests measure neither the left edge nor the width, and its equal-height test opens no browser. A true test fails on main, so f440-28 is no longer `tests_only` and lists the style sheet.
- **Not reused:** the blocked branch's work. The reworked ticket asks for the same checks (no sideways scroll, the hover title, no second line, the dash) in the new file.

## Facts found
- `shown()` in `factory_dashboard/app.py` returns `isoformat()` with no form; `job.html`, `jobs.html`, `run.html`, `runs.html` and `project.html` are the only templates that call it so. `test_the_runs_and_jobs_pages_print_local_times` in `tests/factory_dashboard/test_queries.py` pins the raw form.
- `get_run` in `factory_dashboard/runs.py` looks a run up by `run_dir` alone. 574 names are shared by more than one project; `20261226-104346` is both coucou's and wardrobe-teller's.
- `_efficiency` in `factory_dashboard/agents.py` divides developer time and developer attempts by every merge, lead tickets included: hence Opus's "0.0" minutes and Sonnet's "0.2" attempts a merge.
- Jobs by role on 2026-12-26: 474 of 4,685 are `probe`, 472 of them passed.
- Bench's last job started on 2026-10-06; the page holds 39 jobs.
- Planning's page is 42,689 characters as text, most of it the Archived list, and the desk's 5-second refresh fetches the whole page each time.
- The size check counts Python files only (`size_problems` in `runner/gates.py`), so `dashboard.css` can't trip it. No module here comes near its limit; `tests/factory_dashboard/test_overview.py` reached its own on 2026-12-29 (see the Replan), and `over_limit` is gone since F446.
- On a proposal's review page the "Your review" panel also says "Every point is agreed unless you comment on it" (`#review-status` in `factory_dashboard/templates/proposal.html`), but `dashboard.css` hides that line on a phone, so after 18 a phone no longer says it. "What happens next" there is generic too; left alone, since f112-01 (Plain words for replan) rewords it and it is where a replan says it applies at once, even while paused.
- Ruled out: a merge with F81 (Bring the factory theme to the older pages, the Planning room first), which themed panels and buttons but removed nothing; lighting row 1 of Next in line, which repeats Now but was asked for; a grid behind the pages, taken off by F215.

## Before and after
- `/`
- `/planning`
- `/board`
- `/queue`
- `/history`
- `/memory`
- `/jobs`
- `/jobs/4681`
- `/runs`
- `/agents`
- `/tickets`
- `/milestones`
- `/projects/softfield`
- `/planning/f440/proposals/plan`

## Notes
Let's find opportunities to reduce noise on pages and get somerhing cleaner. Let's make pages more endfieldy too. Let's do a sweep of current pages. For every page highlight things that could be reduced or removed. And what could be cooler

### From F460: On the reduce noise theme this is not necessary as each… (merged by the lead on 2026-12-27)
On the reduce noise theme this is not necessary as each cars is clear on what it is: "Information first, then what needs a look, then your choices. Everything counts as agreed unless you comment or pick another option.

grey edge: for your information
yellow edge: needs a look
orange edge: your choice" -- this is noise too: "This file is yours: press Edit, or change it in any editor (~/.config/softfield/owner.md). The next job reads it as it is."

What was said on F460's thread:
The owner asked for two texts to go, as noise.
1. On a proposal's review page: the sentence "Information first, then what needs a look, then your choices…" and the key of grey, yellow and orange edges, because each card already says what it is. Both are in factory_dashboard/templates/proposal.html (the `lede` and `kinds-key` lines under `kinded`); each point carries its own tag and each group its own heading. tests/factory_dashboard/test_proposal.py checks the key's words. No F440 ticket covers this page.
2. On Memory: "This file is yours: press Edit, or change it in any editor… The next job reads it as it is." The waiting ticket f440-14-queue-history-memory only cuts it to once per part; the owner now calls it noise altogether. tests/factory_dashboard/test_memory.py uses that line to check which files are whose.
Still open: the change to F440's plan for both.
