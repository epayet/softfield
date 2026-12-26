# Milestone F451: Clean-ups from reviews: lead tickets' numbers, Claude's week, the wait plate

> **State:** ready · **Origin:** review · **From:** F420 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
- Simpler: `lead_split` in `factory_dashboard/queries.py` asks the database for each ticket's jobs several times over; read them once with `_by_ticket` and work from that, about 20 lines less. From F420's review.
- Simpler: in `factory_dashboard/overview.py`, `claude_pace` builds Claude's week by hand (its reserve, its rests) where `claude_room` below it asks the runner's `_claude_windows_from`; read the state, the readings and the refusals once for both, about 8 lines less. From F437's review.
- Simpler: in `factory_dashboard/templates/_partials/allowance_bar.html`, `pace_plate` has the same "lead tickets wait until about" plate twice, and the second, for a week under its pace yet at its limit, can never show; drop it, 2 lines less. From F437's review.

## Expected outcome
The numbers on how lead tickets went come from one reading of their jobs, Claude's week is worked out one way for both of its plates, and the "lead tickets wait" plate is written once. Every page and report shows what it shows today.

## Done when
- the lead tickets' numbers read the jobs table with two queries at most, and come out the same (f451-01)
- the pace and the room to spare take Claude's windows from one function, which asks the runner's (f451-02)
- the "lead tickets wait until about" plate is written once, and still shows whenever the week is at its limit (f451-03)
- all gates pass

## What I found (2026-12-26)
- **Lead tickets' numbers:** `lead_split` in `factory_dashboard/queries.py` reads a ticket's jobs in `_ticket_first_started`, then twice through `_lead_jobs`, then again in `_opus_mean_by_diff` for every lead ticket of the project; `_ticket_is_reviewed` asks once more per ticket. Its callers are the Agents page (`factory_dashboard/agents.py`), the weekly report (`factory_dashboard/reports.py`, once per project and week) and a milestone's report (`runner/report.py`).
- **What must not change there:** Opus's mean is the whole project's, whatever the filter; the span looks at the first job of any role, while costs count from the first lead job on.
- **Claude's week:** `claude_pace` in `factory_dashboard/overview.py` answers for a project with no config (a reserve of 30%), and `claude_room` doesn't. `_claude_windows_from` in `runner/waits.py` needs a config, so the no-config case stays in the shared function. Most pace tests run without one.
- **The second plate can show, contrary to the note:** the pace line is `(1 - reserve) × min(1, elapsed + 1/7)` (`pace_line` in `runner/allowance.py`). With `[claude] reserve = 0`, which nothing refuses, it reaches 100% from 86% of the week until the last 10% starts, so a full week is then "on" its pace and at its limit. With the default reserve of 30% it never happens.
- **Near it in the queue, any order works:** f441-01 and f441-02 (F441, Clean-ups from reviews) and f263-03 change other parts of `factory_dashboard/queries.py`; f431-01 (F431, Clean-ups from reviews) changes other parts of `factory_dashboard/overview.py`; f440-16 (F440) removes the points line from the Room to spare plate, in the same macro.

## Decisions
- **D1.** One query reads the jobs of the project's lead tickets, `_by_ticket` groups them, and `_lead_jobs` and `_opus_mean_by_diff` work from the groups. `_ticket_first_started` goes. The milestones with a passed review are read in one query. Findings are read as today.
- **D2.** One private function in `factory_dashboard/overview.py` gives the config, the state and Claude's windows to `claude_pace` and `claude_room`, which keep their names, arguments and answers. Each still calls it, so a page reads twice: the code is written once, and no caller changes.
- **D3.** The two copies of the plate become one, shown whenever `limit` is set, instead of dropping the second.
- **Builds on** `_by_ticket`, `_runner_state` and the runner's `_claude_windows_from`; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f451-01-lead-split-reads-jobs-once (developer, refactor): D1
- f451-02-claudes-week-read-one-way (developer, refactor): D2
- f451-03-wait-plate-written-once (developer, refactor): D3
