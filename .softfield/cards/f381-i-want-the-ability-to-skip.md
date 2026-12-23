# Milestone F381: Skip the job in hand: it stops, keeps its work, and the next job goes

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-23. Base: git tag `f381-i-want-the-ability-to-skip-start`. Report: [`.softfield/reviews/f381-i-want-the-ability-to-skip.md`](../reviews/f381-i-want-the-ability-to-skip.md).
> Planted by the owner on 2026-12-10.

## Notes
I want the ability to skip current job to go to the next one. If I planted something that I want to get in asap, I might want to skip whatever it's doing now. By skipping, I mean going back to it later the same way if the runner was interrupted. I suppose that loses an attempt but that's ok. It's usually developer attempts that I would like to skip as they're slow. There might be a smarter way to pause current attempt and continue later without losing it? Could be future feature

## Expected outcome
From the Queue page's Working now plate, the owner presses Skip on the job in hand. Within a minute the job stops, its work kept on its branch (a Claude job keeps its session), the runner takes the next job in line, and the skipped one comes back at its own place on the board, as after a restart, without counting an attempt against it.

**Done when.** With a developer attempt running and a plant just made, the owner presses Skip on a phone: the row shows "Skipping…" dashed at once; within a minute the attempt stops, the plant's reply runs, and after it the skipped ticket goes on from its branch with the same attempt number, its prompt saying it was paused, not that it failed.

## What happens today (2026-12-10)
- The owner's requests are applied only at the runner's pick (`apply_requests`, `runner/requests.py`), so Pause waits for the job to end ("paused: the runner finishes its job, then holds"), which can be most of an hour for a developer.
- A Ctrl-C mid-job leaves `in_flight` in `state.json`; the next start runs `_recover` (`runner/session.py`): the work is committed on the job's branch, a Claude job keeps its session id in `state.interrupted` and resumes it, a local attempt that had finished only re-runs its gates (`state.regate`), and an unfinished one counts as timed out (`state.timed_out`).
- Each agent's process runs under `procs.run_streaming`, whose `on_tick` (every 30 s) already stops a stuck local attempt (f2-05); the run's heartbeat thread (`_start_heartbeat`) beats through gates and waits too.

## Decisions
- **D1. The `skip` request.** A new owner request, `skip`: subject the in-flight job's key as the Queue page names it (a ticket's id, or `kind · subject` for a job), no value. Unlike every other request it is looked at while the job runs, at least once a minute whatever the job is doing (an agent, a gate, a wait for a check), not at the pick. A skip whose subject is no longer in flight is answered "it had ended" and does nothing.
- **D2. A skip is an interruption, inside the run.** The job unwinds as a Ctrl-C mid-job does: its processes stopped (`procs`), then `_recover` puts its work away (branch commit, Claude session kept, a finished attempt re-gated). The run goes on to its next pick: no restart, no report, no stale heartbeat. Once the runner is merging or committing a job's result to main, the skip is too late and is answered so; a merge is never cut.
- **D3. A skip costs no attempt** (the owner said losing one was fine; the lead recommends not). Today an interruption counts as a timed-out attempt, and timeouts push a ticket toward a Claude direction (`needs_direction`): a skip, which is nobody's fault, would buy a direction. So `_recover` given a skip neither adds to `state.timed_out` nor drops the attempt; the next attempt keeps its number and its prompt says the attempt was paused to let other work go first, with the changes it had made kept on the branch (the `earlier` files a resumed ticket already gets). A Claude job resumes its session as after a limit.
- **D4. The next job goes first, once.** The skipped job is passed over at the very next pick only (`state.skipped`, cleared by that pick): the requests the owner sent before or with the skip are applied first (a plant's reply then goes before any ticket, as planner jobs do), and the next line in the board's order runs. After that the skipped job is back at its own place. If nothing else can go, it goes on at once. Within its project only: the round across projects doesn't change.
- **D5. Where the button is.** On the Queue page's Working now plate, as in `.softfield/cards/f381-mockup/skip.html` (Proposed): a "Skip" button on the running row's plate, with one line saying what it does and what goes next ("Stops it, keeps its work, and takes row 2: f376-01-say-who-has-the-web"). Pressed, the row shows "Skipping…" with the dashed on-its-way edge at once and the button goes; a skip asked doesn't appear in On its way (it acts within a minute, not at the pick). Not in the top bar: a slow developer is a decision to take with the line in view, and a one-tap sign beside Pause on a phone is too easy to hit.
- **D6. Any job.** Every kind `_recover` puts away can be skipped (developer attempts, lead tickets, directions, escalations, reviews, planner replies); a Claude job loses nothing, since its session resumes.
- **Builds on and makes removable (ADR 52 item 5):** builds on `owner_requests`, `procs`' process groups, the heartbeat thread and `_recover`. Removes nothing: no mechanism stopped a job on the owner's word before.

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f381-01-skip-stops-the-job | lead | D1–D4, D6 | |
| f381-02-skip-on-working-now | developer | D5 | 01 |

## Before and after
- `/queue`

## Later
- **A paused local attempt that resumes its own conversation** (the owner's "smarter way"). OpenCode can continue a session by its id (`stream_facts(lines).session_id` already reads it), so a skipped attempt could go on where it stopped instead of starting a fresh attempt from the branch. Cost: LM Studio drops the attempt's cached context, so the resume first re-reads up to ~97k tokens (minutes on this machine), and a long conversation is also where the local model loops. Worth trying once D3's numbers show how often a skipped attempt passes on its next go.
