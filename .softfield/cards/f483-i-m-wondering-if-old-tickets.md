# Milestone F483: An old ticket is checked against today's code by the job that builds it

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f483-i-m-wondering-if-old-tickets-start`. Report: [`.softfield/reviews/f483-i-m-wondering-if-old-tickets.md`](../reviews/f483-i-m-wondering-if-old-tickets.md).
> Planted by the owner on 2027-01-02.

## Notes
I'm wondering if old tickets should maybe get a quick replan check before starting

## Expected outcome
A lead ticket that waited two weeks or more is checked against today's code by the job that builds it, at no extra job. When only a detail moved, it corrects the detail and builds; it stops for the owner only when the ticket's goal no longer holds.

## Done when
- A lead ticket queued 14 days ago or more starts with a note: the day it was queued, and how to see what changed in its files since.
- The note says when to correct and build, and when to stop.
- A younger ticket starts as it does today.

## How to test it
Open the log of a lead ticket that waited more than two weeks: its message ends with the note. If the job corrected something, the card's doc says what.

## Decisions
- **D1 No separate check job.** The job that builds the ticket does the check: it reads the same code anyway. A check before each old ticket would cost more than the stale tickets do (see "What we know").
- **D2 Old means 14 days since it was queued,** a constant in `runner/lead_job.py`, not a setting. The day is the newest commit that added the file to `.softfield/tasks/ready/`; a move of the whole tasks folder, as F139's, isn't one (the review, 2027-01-02). When git can't tell, there is no note and the ticket runs: the note never stops a job.
- **D3 What the note says.** Look at what changed in the ticket's files since that day, and at the ADRs accepted since. Then:
  - a detail moved (a rule now in another file, a count or a size, a renamed function) and the goal still holds: correct it, build the ticket, and add one line to the card's doc saying what was corrected. `files:` is a pointer, not a limit (`runner/instructions/task-format.md`), so another file may be the right one;
  - the goal is already met, or what it is about is gone: change nothing and say so, as today;
  - a later decision of the owner's goes against it: change nothing and say which, as today.
- **D4 Lead tickets only.** A developer's ticket gets no note: a small local model shouldn't decide whether a plan still holds, and its escalation already brings the lead.
- **Replaces** the end of F25's D1 ("nothing checks again when a ticket is picked … Revisit if a stale ticket really happens"): it has happened. F25's reason, no Claude call per ticket, still holds.
- **Builds on** `run_lead_task` and `LEAD_TICKET`. **Makes removable:** nothing. No ADR: no gate, cap or format changes.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | an-old-ticket-says-its-age | lead | 3 | – | D1–D4 |

## What we know (2027-01-02)
- **Measured on every ticket first started since 2026-10-20 with a known plan approval (963):** lead tickets that waited 14 days or more: 99, of which 6 were blocked (6%). Younger ones: 388, 13 blocked (3%). Developer tickets of 14 days or more: 39, 1 blocked, 9 escalated (23%, against 14% of the younger ones): too few to say that age is why.
- **Stale tickets that stopped, seven,** all having changed nothing:
  - a detail had moved: f215-02 and f301-02 (F180 moved the rule to another file), f342-04 (a size target, the file had grown), f303-01 (a list of five files over the limit, nine by then; that list is also in an ADR, so it might still stop);
  - a later rule went against it: f277-01 (ADR 54, a pause holds everything);
  - nothing left to do: f197-04 and f81-13 (the buttons had been replaced). Both came from checkpoints, so they aren't among the 99.
  - f357-03 was old and blocked too, but for an import rule its plan got wrong, not its age.
- **What those seven cost:** about $2.30 for the jobs that stopped and $10.20 for the lead's replies, $12.50 in all, plus an approval each. f301-02 and f342-04 then waited 31 and 37 hours to run.
- **What a separate check would have cost:** 99 checks at a Sonnet checkpoint's $0.30 is about $30; at an Opus reply's $1.57, about $155. A stale ticket would still need its replan and the owner's approval after it.
- **The line now:** of 123 waiting tickets, 53 were approved more than 14 days ago, 42 of them more than 30.
- **Pre-flight can't see these:** it checks that the paths and names a ticket mentions exist (`preflight` in `runner/tasks.py`). In f215-02's case the file existed; the rule in it had left.
- **Not measured:** an old ticket that merged although later work had made it wrong. Its checkpoint and review would be the ones to find it.
- **Related, not repeats:** F25 (the check when a seed is planted, done), F73 (a draft plan that waits says its age, D4), F443 (repoints two stale tickets by hand).
