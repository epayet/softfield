---
id: f483-01-an-old-ticket-says-its-age
milestone: f483-i-m-wondering-if-old-tickets
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/lead_job.py
  - runner/prompts.py
tests:
  - tests/runner/test_lead_job.py
  - tests/runner/test_prompts.py
---

### Goal
A lead ticket that waited two weeks or more starts with a note saying how old it is, so the job checks it still holds, corrects a detail that moved and builds it, instead of stopping.

### Context
Read D1 to D4 in `.softfield/cards/f483-i-m-wondering-if-old-tickets.md`, and the stale tickets listed there under "What we know".
- `run_lead_task` in `runner/lead_job.py` builds the job's prompt from `LEAD_TICKET` in `runner/prompts.py`. The note is a second constant beside it, added to the end of the prompt, as `LEAD_STEP_UP_NOTE` is for a second attempt.
- The day it was queued: the committer date of the newest commit that added the ticket's file to `.softfield/tasks/ready/` (`--diff-filter=A`). The file's last change won't do: a sweep over many tickets touches it (f215-02's on 2026-12-27). The clock is `session.now()`.
- A `files:` entry may not exist yet, so the command the note gives needs `--` before the paths.

### Done when
- a lead ticket queued 14 days ago or more has a prompt that gives the day it was queued and the `git log --since` command on its own `files:`
- a lead ticket queued less than 14 days ago has the same prompt as today
- a ticket whose day git can't tell runs with the same prompt as today
- the note says D3's three cases: a detail that moved, a goal already met or gone, a later decision against it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
