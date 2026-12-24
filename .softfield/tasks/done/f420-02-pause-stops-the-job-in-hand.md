---
id: f420-02-pause-stops-the-job-in-hand
milestone: f420-now-that-that-we-can-safely
difficulty: 6
depends_on: [f420-01-a-stopped-job-is-no-attempt]
files:
  - runner/session.py
  - runner/loop.py
  - runner/requests.py
  - runner/cli.py
  - docs/workflow.md
  - .softfield/adr/22-one-visible-queue.md
  - .softfield/adr/54-pause-holds-planning.md
tests:
  - tests/runner/test_session.py
  - tests/runner/test_loop.py
  - tests/runner/test_milestone.py
  - tests/runner/test_requests.py
  - tests/runner/test_cli.py
agent: lead
area: factory
---

### Goal
The owner's pause stops the job in hand within seconds, its work kept, and the resume goes on with that job.

### Context
- Read `.softfield/adr/64-a-pause-stops-the-job-in-hand.md` and D1–D5 of `.softfield/cards/f420-now-that-that-we-can-safely.md`.
- The stop to reuse, in `runner/session.py`: `take_run_now` (the heartbeat's look, across the projects in `run_now_from`), `_stoppable`, `put_away_skipped` with `gives_way`, `_pause_holds`. `skippable` in `runner/loop.py` wraps each job.
- The hold: `apply_owner_requests`, `sync_pause`, `project_round`, `work_queue` and `project_pause` in `runner/loop.py`; `_pause`, `_pause_project` and `take_switches` in `runner/requests.py`. **A pause is applied only when its own project's turn comes, so after a stop another project's job could start first.**
- `_start_heartbeat` looks at requests at each 30 s beat. `wait_for_claude` sleeps up to 15 minutes for a passing error.
- `test_a_pause_lets_the_job_finish_then_holds_until_the_owner_resumes` in `tests/runner/test_loop.py` pins the old rule: change it and its name (bug-49 says it also flakes). `test_run_now_stops_the_job_in_hand_and_its_row_is_the_next_to_start` is the example to follow.
- Test through `project_round` or `run_projects` with two projects, not one project's queue alone.

### Done when
- while a job that can be stopped runs, an open `pause` of any project the run serves stops it: no attempt counted, a Claude session kept, main checked out clean, and the job's row and the run's report say "paused by you"
- this holds for a developer's attempt, a lead ticket, a planner's reply and a review's round (no stop recorded, the round not counted, its row open)
- no job of any project starts between the stop and the hold, also when the pause was sent on a project other than the running job's
- after the resume, what the owner sent meanwhile is applied and their replies go first; then the stopped job goes on at its own place, not passed over, with the same attempt number
- a job that Run this now had started is the first to go after the resume, unless the owner asked for another row since
- a pause followed by a resume before the look stops nothing
- once a result is going to main nothing is cut, and the pause takes hold when it is done; Copilot's pre-review and a `softfield milestone` review end first too
- a `pause_project` stops the job in hand only when it is of that project and isn't a planner's or a setup's; another project's job runs on
- the owner's pause, skip and Run this now are looked for every 5 seconds while a job runs; the heartbeat is still written every 30
- a job waiting out a passing error or an expired login stops within seconds of a pause or a skip, not when the wait ends
- the results of `pause` and `pause_project`, and what `softfield pause` prints and its help, no longer say the job finishes first
- `docs/workflow.md` says what a pause does, beside the paragraphs on Skip and Run this now; ADR 54 item 3 and ADR 22 item 5 point to ADR 64
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
