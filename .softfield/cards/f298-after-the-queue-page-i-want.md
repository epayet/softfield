# Milestone F298: History: what ran, card by card, with the meter and the reason at each pick

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-11-25.

## Notes
After the queue page, I want a reverse one to see what happened. History?

2026-12-03, the owner: or playback? also i find the what happened section on the overview hard to read. it'd be good to see the state of claude meter at the beginning of each ticket playback and some way to understand why that ticket was prioritised at that point. also whenever there was a checkpoint, a failed attempt, a direction, a sonnet take over, a copilot pre-review etc, which job ran all of that is not clear on the overview page, maybe that's fine but the history/playback page could be more thorough

## Expected outcome
One page, History, tells the night as it ran: card by card, every job in order (attempts, directions, Sonnet taking over, escalations, probes, checkpoints, pre-reviews, reviews), who ran each and why that agent, and for each ticket the Claude meter when it was picked and why it went then. Play steps through it. The Overview's While you were away shrinks to one line per card and links to it.

## Done when
- `/history` shows the chosen stretch newest first, as in the mock-up, on a phone and a wide screen.
- Every job of the stretch is on it once, under its card, with its agent, role in plain words, outcome, time and cost.
- Each ticket's first job carries the meter readings of that moment and, for jobs started after ticket 01 lands, the runner's own reason for picking it.
- The Overview's While you were away is one line per card.
- `/timeline` is gone and sends to `/history`.

## Mock-up
`.softfield/cards/f298-mockup/history.html` (Today / Proposed; real jobs of 2–3 Dec).

## Before and after
- `/`
- `/history`
- `/timeline`

## Decisions
- **D1. One page, History (`/history`), the queue's reverse.** Newest first, in the stretch chosen (since you last looked, today, the last 24 h; the replay bar's stretches). It is cut in **chapters**: a chapter is one card's (or bug's) jobs that ran one after another; when the runner turns to another card, a new chapter starts, so the page reads in the real order. A chapter's head: the card's key, title, project, its span, how many tickets and jobs, its Claude cost. Inside, jobs in time order, under the ticket they belong to; a card's own jobs (checkpoint, pre-review, review) sit between the tickets at the time they ran. A planner job is a chapter of its own card. All projects show, each chapter with its project's plate.
- **D2. Each job is one line:** its start time, its role in plain words (attempt N, direction, last attempt, escalation, lead ticket, probe, checkpoint, pre-review, review, planner reply), the agent in its colour, what came of it (merged, passed, failed, ran out of time, stopped), how long, its cost when it has one, and under it "why <agent>" from `jobs.routing_reason`. A queued job also says why it was queued (`work_queue.reason` through `started_job`). Probes are a small muted line. Each line links to `/jobs/<id>`.
- **D3. Each ticket opens with its start plate:** the readings of Claude's 5-hour and week windows and Copilot's month at its first job (the last `usage_events` reading at or before the start, any Claude agent, its `resets_at` for the 5-hour), drawn as the Overview's meters; and **Why then**, the runner's reason (D4). A job from before D4 says "not recorded then".
- **D4. The runner records each pick.** A new column `jobs.picked_why` (TEXT, JSON) is written when a job starts from a pick: `{"sentence": <the plan's sentence>, "reason": <the picked line's reason>, "passed": [<up to 3 lines above it that waited: their project, kind, subject and wait>]}`, from the `FactoryPlan` the runner already builds at each pick (`runner/loop.py` `factory_plan`, `runner/dispatch.py` `PlanLine`). Jobs started outside a pick (a probe, a second attempt in the same turn) leave it NULL and show their ticket's plate only. Builds on: the F279 plan; makes nothing removable by itself (the Queue page still reads `queue_plan`).
- **D5. Play** (stretch): a bar like the floor's replay bar (Play, ◀ ▶, speed) steps through the jobs oldest first, opens the chapter and rings the step; the ring is ink, never a status colour.
- **D6. The Overview's While you were away becomes one line per card:** the card key and title, then "N merged", what went wrong said in words on the same line ("f123-02: qwen ran out of time twice, Sonnet finished it"), the span and the cost; the head counts stay; the goals move to History; a link "The whole night, step by step, in the History ›". Same data as `away` (`factory_dashboard/queries.py`) grouped by card; `AwayTicket` stays for the grouping.
- **D7. History replaces the Timeline page.** `/timeline` redirects to `/history` keeping `project`; `factory_dashboard/timeline.py`, `factory_dashboard/templates/timeline.html`, its chart in `factory_dashboard/static/charts.js` and `tests/factory_dashboard/test_timeline.py` go, and the menu's Timeline entry becomes History ("what ran, in order, and why"). The Jobs page stays: it is the raw list.
- **D8. Files:** the page lives in `factory_dashboard/history.py` (route and data, as `factory_dashboard/queue.py` does) and `factory_dashboard/templates/history.html`; styles join `dashboard.css`, a new token first (`--now-ring`).
