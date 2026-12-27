---
id: f440-03-jobs-list
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 5
depends_on: [f440-01-short-times, f440-02-page-plate-on-runs]
files:
  - factory_dashboard/jobs.py
  - factory_dashboard/templates/jobs.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_jobs.py
---

### Goal
The Jobs page shows seven readable columns, leaves out the runner's checks that Claude is back, and filters by picking from a list.

### Context
The picture to build is Proposed under "/jobs" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1, D3 and D8 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `factory_dashboard/templates/runs.html` is the worked example: the page plate, and the line that says how many rows are left out.
- `def list_jobs` in `factory_dashboard/jobs.py` builds the filters. The checks are the jobs whose role is `probe`.
- The agent's colour is `style="--who: var({{ agent | agent_token }})"`, as in `factory_dashboard/templates/agents.html`; the outcome's pill is in `factory_dashboard/templates/job.html`.
- `tests/factory_dashboard/test_jobs.py` reads today's columns: change its cell positions, and keep every fact it checks that the page still shows.

### Done when
- the columns are Started (the link to the job), Project (with more than one), Ticket or card, Role, Agent, Outcome, Minutes
- Outcome is a pill: green lamp for passed, red for failed, the plain one for the rest, always with its word; a failed check's name stands beside it
- probe jobs aren't listed or counted; a line under the table says how many are left out, with a link (`all=1`) that lists them; `role=probe` lists them without it
- Agent, Role and Outcome are select lists of the values the jobs have, with "any" first and the chosen one selected; Ticket stays a text box, and Milestone, now labelled Card, takes a short key (F314) as well as the long one
- the link to all jobs keeps the filters that are set, and the plate's number is the jobs that match
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 5601
gate_failures: ['stopped', 'lint']
tokens: 6670463
```
