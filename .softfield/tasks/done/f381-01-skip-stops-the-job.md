---
id: f381-01-skip-stops-the-job
milestone: f381-i-want-the-ability-to-skip
difficulty: 6
depends_on: []
files:
  - runner/requests.py
  - runner/session.py
  - runner/procs.py
  - runner/loop.py
  - runner/dispatch.py
  - runner/developer_job.py
  - runner/prompts.py
  - factory_dashboard/requests.py
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_session.py
  - tests/runner/test_dispatch.py
  - tests/runner/test_developer_job.py
agent: lead
area: factory
---

## Goal
The owner's `skip` request stops the job in hand within a minute, puts its work away as an interruption does, costs it no attempt, and lets the next job in line run before it comes back to its place.

## Context
- Read `.softfield/cards/f381-i-want-the-ability-to-skip.md`, "What happens today" and Decisions D1–D4 and D6.
- Requests: the kinds and their handling in `runner/requests.py` (`apply_requests`, `PAUSE` and `_pause` as the closest example); the dashboard accepts the kinds the runner lists (`factory_dashboard/requests.py`).
- The stop: `procs.run_streaming`'s `on_tick` and the live process groups (`_live`, `_stop`, `stop_all`) in `runner/procs.py`; the heartbeat thread `_start_heartbeat` in `runner/session.py`; the Ctrl-C path in `run_projects` (`runner/loop.py`). Claude jobs and gates wait in a worker thread (`session.with_progress`).
- The recovery: `_recover` in `runner/session.py` (`state.interrupted`, `state.regate`, `state.timed_out`); a developer ticket's restart in `run_task` (`runner/developer_job.py`: `cut_off`, `resumed`, `earlier`, `_prompt`).
- The pick: `dispatch.pick` and `dispatch.plan` (`runner/dispatch.py`), called from `work_queue` (`runner/loop.py`).

## Done when
- `skip` is a request kind: subject the in-flight job's key (a ticket's id, or the job's kind and subject), no value. A skip whose subject isn't the job in `state.in_flight` is answered "it had ended" and changes nothing.
- While a job runs, an open `skip` for it is found within 60 seconds whether an agent, a gate or a check is running; the job's process groups are stopped and the job unwinds into `_recover`, then the same run goes on to its next pick: the run's row isn't ended, no report is written, the heartbeat keeps beating.
- A skip that arrives once the job's result is being merged or committed to main is answered "too late: it had finished" and the merge completes.
- A skipped local attempt that hadn't finished commits its work on `task/<id>` as "wip <id> attempt N (skipped)", adds nothing to `state.timed_out`, and its ticket's next attempt keeps number N with a prompt saying it was paused to let other work go first and listing the files it had changed; one that had finished re-runs only its gates, as today. A skipped Claude job keeps its session and resumes it.
- The skipped job is passed over at the next pick only (`state.skipped`, cleared by that pick); requests applied at that pick (a plant) come first; if nothing else can go, the skipped job goes on.
- The job's note and the run report say "skipped by you", so a review can count skips apart from interruptions and timeouts.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
