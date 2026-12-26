---
id: f451-01-lead-split-reads-jobs-once
milestone: f451-clean-ups-from-reviews-12
area: factory
difficulty: 3
refactor: true
depends_on: []
files:
  - factory_dashboard/queries.py
  - tests/factory_dashboard/test_queries.py
tests:
  - tests/factory_dashboard/test_queries.py
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_agents.py
---

### Goal
`lead_split` reads the lead tickets' jobs from the database once, and works every number out from them.

### Context
D1 in `.softfield/cards/f451-clean-ups-from-reviews-12.md`. All the code is in `factory_dashboard/queries.py`, under the heading "lead split": `def _opus_mean_by_diff`, `def _lead_jobs`, `def _ticket_first_started`, `def _ticket_is_reviewed` and `def lead_split`.
- One query reads every job of the project's lead tickets, by job id; `def _by_ticket` groups them. Follow `def _savings_of`, which works from rows already read.
- `_lead_jobs` takes a ticket's jobs instead of the connection, and `_opus_mean_by_diff` takes the grouped jobs. `_ticket_first_started` goes.
- `_ticket_is_reviewed` asks once per ticket: read the milestones with a passed review in one query instead. `_ticket_findings` reads findings, not jobs: leave it.
- **Three rules that are easy to lose:**
  - Opus's mean is over the whole project, whatever `key`, `start` and `end` keep. So the jobs read are the project's, not one milestone's.
  - `start` and `end` look at the ticket's earliest `started` of any role, a developer's job before the lead took over included. A job with no `started` is skipped, and a ticket with none is left out.
  - The costs and attempts count only from the first `lead-ticket` job on.

### Done when
- `lead_split` and what it calls read the `jobs` table with two queries at most (the tickets' jobs, the passed reviews), however many tickets there are
- a new test: a lead ticket whose developer job started before `start`, and whose lead job started after it, is in no row
- a new test: with `key="f2"`, a Sonnet ticket's would-have uses Opus's mean from a ticket of `f1`
- both new tests pass on main's code too, and existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
