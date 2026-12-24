# Milestone F298: History: what ran, card by card, with the meter and the reason at each pick

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f298-after-the-queue-page-i-want-start`. Report: [`.softfield/reviews/f298-after-the-queue-page-i-want.md`](../reviews/f298-after-the-queue-page-i-want.md).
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
- Scrolling down the History always goes back in time, inside a card too (D9).
- "When it was picked" and every reason are in one fold a ticket, closed until tapped (D10).
- An opened fold shows the pace at that pick, and says what the white bar and the yellow post are (D12).

## Mock-up
- `.softfield/cards/f298-mockup/newest-first.html` (Today / Proposed; real jobs of 22–23 Dec, for D9–D12, tickets 10–12).
- `.softfield/cards/f298-mockup/history.html` (the first plan's; real jobs of 2–3 Dec).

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

After the owner's look at the built page (2026-12-23), tickets 10–12:
- **D9. Newest first everywhere** (replaces D1's "inside, jobs in time order"): the tickets inside a chapter and the jobs inside a ticket run newest first too. The ticket's name and goal stay on top of its jobs; its pick goes under its oldest job, where it happened. Spans still read start → end. `Chapter` and `Block` stay oldest first in `factory_dashboard/history.py`; only the template reverses. Play keeps going oldest to newest, so it moves up the page.
- **D10. One fold a ticket holds the reasons** (replaces D2's "why" under each job and D3's open plate): closed, it reads "When it was picked · 23:10"; open, it has the meters, Why then, The order then (the stored `sentence`, which the page dropped until now), Passed over, and a reason line a job. A block with no plate reads "Why this agent".
- **D11. Makes removable:** the script's sort and `data-t`, `Block.heading` ("F412's planner reply", which repeats its job line), the `.route` styles.
- **D12. The pace at each pick:** Claude's week and Copilot's month get the Overview's dashed post and stripe, worked out for the job's start from the stored reading and `runner/allowance.py`'s `pace_line`. One function in `factory_dashboard/overview.py` serves the Overview and the History. The closed fold says "Claude over pace" when it was, and nothing else. The white bar and the post are named in words in the open fold. Claude's 5-hour has no pace: it is a rolling cap.

## Found while planning (2026-12-23)
- The white bar is the owner's mark, `.meter > .mark`, at 75% of the 5-hour window and 70% of the week (`FIVE_HOUR_MARK`, `WEEK_MARK` in `factory_dashboard/overview.py`). Its meaning is only in a `title`, which a phone never shows.
- `picked_why.sentence` is stored for all 36 picks since 22 Dec 14:31 and shown nowhere on the History: 27 "Your board's order…", 9 "The fast lane goes first". None was made over the pace yet, and none passed over a waiting line.
- Paces checked by hand with the runner's rule: 22 Dec 23:10 week 20% used, pace 23%; 3 Dec 03:49 week 74% used, pace 35%.
- Whether the owner's "keep board order" lever was on at a pick isn't stored by itself; the stored sentence already says what the order was, so nothing is added for it.
- On this card the local model's first passes left Done when lines undone (the review, section 8), so tickets 11 and 12 are the lead's and only 10 is a developer's.
