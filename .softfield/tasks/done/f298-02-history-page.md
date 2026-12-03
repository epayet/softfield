---
id: f298-02-history-page
milestone: f298-after-the-queue-page-i-want
difficulty: 6
depends_on: []
files:
  - factory_dashboard/history.py
  - factory_dashboard/templates/history.html
  - factory_dashboard/app.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
area: factory
---

## Goal
A History page at `/history` tells the chosen stretch card by card, newest first: every job in the order it ran, who ran it, why that agent, and what came of it.

## Context
- The picture to build: `.softfield/cards/f298-mockup/history.html` (Proposed, the History part; leave out the start plates and the Play bar, later tickets add them).
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D1, D2 and D8.
- Follow `factory_dashboard/queue.py` and `factory_dashboard/templates/queue.html` for a page with its own module and route, registered in `factory_dashboard/app.py`.
- The stretches and their start times: the replay bar's (`#replay-span` in `factory_dashboard/templates/overview.html`) and `away_partial` in `factory_dashboard/overview.py`.
- The data: `jobs` (`role`, `agent`, `attempt`, `started`, `ended`, `outcome`, `cost_usd`, `routing_reason`), `tickets`, `milestones` (key and title), `runs` and `projects`; a queued job's reason is `work_queue.reason` where `work_queue.started_job` is the job. Costs as the Overview counts them: `dollars` in `factory_dashboard/queries.py`.
- Plain words for roles and outcomes: `developer` with attempt N is "attempt N", `last-attempt` is "last attempt", `lead-ticket` is "lead ticket", `timeout` is "ran out of time"; agents by the display names the Overview uses.

## Done when
- `/history` lists the stretch's jobs in chapters, newest chapter first: a chapter is one card's jobs that ran one after another, and a new one starts when the runner turns to another card; inside, jobs run oldest first under their ticket, a card's own jobs (checkpoint, pre-review, review, planner reply) at their time between the tickets.
- A chapter's head shows the card's key, title, project, its first start to last end, its ticket and job counts and its Claude cost; every project's jobs show, each chapter with its project.
- Each job line shows its start time, role in plain words, agent in its colour, outcome, how long, its cost when it has one, "why <agent>" from `routing_reason`, the queued job's reason when there is one, and links to `/jobs/<id>`; probes are a small muted line.
- A stretch with no jobs says so in one line; the page reads on a phone (390 px) and a wide screen as in the mock-up.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 2349
gate_failures: ['ruff', 'stopped']
tokens: 1956682
```
