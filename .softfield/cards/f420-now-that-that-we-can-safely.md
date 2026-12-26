# Milestone F420: Pause stops the job in hand within seconds, and Resume goes on with it

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f420-now-that-that-we-can-safely-start`. Report: [`.softfield/reviews/f420-now-that-that-we-can-safely.md`](../reviews/f420-now-that-that-we-can-safely.md).
> Planted by the owner on 2026-12-24.

## Notes
Now that that we can safely skip jobs let's make the pause button do the same and be able to pause fast and play back where it was safely

## Expected outcome
The owner presses Pause and within seconds the job in hand stops, its work kept, and the factory is paused with the folder safe to use. Resume answers what they sent meanwhile, then goes on with the same job where it was.

**Done when.** With a developer's attempt running, the owner presses Pause on a phone: the bar says at once that it is stopping that ticket, and within about half a minute it says "Paused by you since …", with main clean. They press Resume: the same ticket goes on, with the same attempt number, in the same conversation, and its rating hasn't dropped for the stop. The same with a lead ticket and a review, which go on in their Claude session.

## What happens today (2026-12-24)
- A `pause` request is read only at the runner's pick (`apply_requests`, `take_switches` in `runner/requests.py`), so it waits for the job in hand. The 11 pauses since 1 December took from 1 second to 101 minutes, 24 in the middle; 5 were resumed before they took.
- Skip and Run this now are looked for on the heartbeat, every 30 s (`take_skips`, `take_run_now` in `runner/session.py`). The six skips so far were answered in 2 to 24 s.
- The two already share the stop (`procs.cut`) and the putting away (`put_away_skipped`, with `gives_way` for a job that isn't passed over).
- `_pause_holds` (`runner/session.py`) already says whether a pause is asked or holds, across the projects a run serves.
- **A stopped attempt counts as a failed one.** Its job row is `failed`, noted "skipped by you". `rating_store.COUNTED` leaves out `refused`, `transient` and `parked` notes only, though the comment above it says skipped too. So each skip lowers the local model's rating and its "first attempt" score (5 rows so far). The dashboard's `NOT_ATTEMPTS`, `_ticket_owner` and `_stopped_short` have the same gap.
- **The job row's attempt number climbs** after a stop in the same run (`next_number` in `_develop`): m18-49's first attempt shows as 1, 2, then 3, though the runner still counted one.
- **A stopped local attempt starts a new conversation.** `run_opencode` (`runner/local_model.py`) never passes a session. Of the four tickets skipped mid-attempt, two passed on the next go, and two (f406-01 after 40 minutes, m18-56 after 30) failed twice more and went to Sonnet. Too few to blame the lost conversation, but it is the one thing a stop loses.

## Decisions
[ADR 64](../adr/64-a-pause-stops-the-job-in-hand.md) carries the rule. The joints:
- **D1. Same stop, same putting away.** The heartbeat finds an open pause (the newest of pause and resume, in any project the run serves) and stops the job in hand through the path Run this now uses. The request stays open until the pick takes it, so the bar says "pausing" until the job is put away and main is clean.
- **D2. Nothing starts in between.** After the stop, the pause is taken before any project's lane, reply, queued job or ticket, whichever project's row the request is on.
- **D3. Its place.** The stopped job isn't passed over (`state.skipped` stays unset). One that Run this now had started is asked for again with a new `run_now` request, which already waits for the resume.
- **D4. A project's pause** stops the job in hand only when it is that project's, and never a planner's or a setup's job.
- **D5. Its note is "paused by you"**, not "skipped by you", in the job's row and the run's report.
- **D6. Not an attempt.** One list of notes says which jobs stopped short; the ratings, the planner's scores and the dashboard's counts all read it. An attempt that had finished and only had its gates run again ("…; its gates ran again") still counts.
- **D7. The same conversation.** A stopped OpenCode attempt keeps its session id, and its next go, on the same agent, carries on in it. If it can't, it starts anew from its branch as today. This serves Skip and Run this now too.
- **No mock-up:** the top bar and the Projects page keep their layout; only their words change.
- **Builds on and makes removable (ADR 52 item 5):** builds on F381's stop, F415's `run_now` and ADR 54's hold. It adds no table, setting, page or request kind, and removes the "after this job" wording and the four separate lists of notes that aren't attempts.

## Tickets
| Ticket | Agent | Difficulty | Decisions | Waits for |
|---|---|---|---|---|
| f420-01-a-stopped-job-is-no-attempt | lead | 3 | D6 | |
| f420-02-pause-stops-the-job-in-hand | lead | 6 | D1–D5 | 01 |
| f420-03-the-bar-says-it-stops | lead | 3 | ADR 64 item 1, the words | 02 |
| f420-04-a-stopped-attempt-keeps-its-conversation | lead | 5 | D7 | 02 |

03 is the lead's because `tests/factory_dashboard/test_requests.py`, which is protected, asserts the old words.

## Found while planning (2026-12-24)
- F6 listed "a pause asked mid-job that stops the job" under Later; no other card asks for it.
- The bar posts its pause to the project it shows, which can be a poll old, hence D2's "whichever project".
- A job waiting out a passing error sleeps in `wait_for_claude` for up to 15 minutes; a stop only bites at its next command, so ticket 02 ends that wait too.
- Waiting tickets that touch the same code: bug-67 (a resume starts a new round), bug-68 (the plan reads the pause from the database) and bug-49 (a flaky pause test that ticket 02 rewrites). None conflicts.
- OpenCode's CLI page (https://opencode.ai/docs/cli/, read 2026-12-24) doesn't list the flags of `opencode run`, so ticket 04 starts from the installed command's own help.
- **Ticket 04's trial** (OpenCode 1.18.32, the local Qwen, one run of each): `opencode run --session <id>` takes a new message, `--format json` and `-m`. A session stopped in its second step went on under the same id and still knew its first message and the files it had read.
  - Seconds from the request to the first step: **103 resumed** (24,967 tokens, none reported as cached), **5 new** with the model loaded and the 12,500-token opening probably still in LM Studio's cache, **109 new** with the model to load first.
  - At that pace (about 240 tokens a second) a 67k to 130k conversation would take about 5 to 9 minutes to re-read: an estimate, not measured. It fits in the 20 minutes without an edit, but takes a good part of them.
  - A session OpenCode doesn't have ends at once: exit 1, "Session not found", no stream.
- F416's review suggested keeping a stopped Claude job's cost; pauses will make more such rows. Not planted yet, not in this card.
