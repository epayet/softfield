# Milestone F400: Pausing keeps the top bar's job time and attempt, and nothing moves

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-22. Base: git tag `f400-pausingthe-runner-on-desktop-stops-showing-start`. Report: [`.softfield/reviews/f400-pausingthe-runner-on-desktop-stops-showing.md`](../reviews/f400-pausingthe-runner-on-desktop-stops-showing.md).
> Planted by the owner on 2026-12-17.

## Notes
pausingthe runner on desktop stops showing the number of attempts and current time it's at, with some layout shifting

## Today (read in the code, 2026-12-17)
- The top bar's "Job" plate (F272, The top bar says how long the job has run and which attempt it is) is drawn by `factory_dashboard/templates/_partials/bar_status.html` only when `Status.job_for` is set; F272 D1 meant it "whenever the words name a live job".
- `factory_status` in `factory_dashboard/app.py`: once a pause is asked (`asked == "pause"`) and a ticket's job still runs, it returns `Status(pausing, "warn asked", "resume", dot=dot)` with no `job_for` and no `attempt`, so the plate goes while the job goes on (the dot stays: the job is still lit). A pause takes only at the runner's next pick, so this lasts the rest of the job: minutes. The bug: the job's readout is dropped, not the job.
- Once the pause has taken ("Paused by you since …"), only a planner's or a setup's job carries `job_for`: right, as a ticket's job has ended by then.
- The layout shift has two causes:
  1. The plate (about 150 px from 1200 px wide) leaving at the first poll after the tap.
  2. The tap's script in `factory_dashboard/templates/base.html` (`htmx:beforeRequest`) removes the ⏸ sign at once (`button.remove()`), so the bar shrinks by the sign's width; the next poll brings ▶ back and it grows again. The same script sets the words' `textContent`, which also wipes the phone's `.jobline` and `.on` lines in the tapped words until the next poll.
- Tests that pin today's behaviour: `tests/factory_dashboard/test_app.py` (`test_pause_in_the_top_bar_shows_pausing_at_once_and_posts_a_pause` and `test_pause_survives_a_stale_live_poll` assert the sign is gone after the tap); the status table near `_pause_asked` checks the words.
- Ruled out: the words' own change ("Running: coucou · f1-04-live" to "Pausing after f1-04-live · coucou") is a few characters and is the asked state the owner wants to see; it stays.

## Expected outcome
Pressing ⏸ while a ticket's job runs changes the words to "Pausing after …" with the dashed edge, and nothing else moves: the Job plate keeps counting the time and the attempt until the job ends, and the sign keeps its place.

**Done when:** f400-01 and f400-02 are merged. To test, on a desktop wider than 1200 px while a developer ticket runs: press ⏸. The words say "Pausing after <ticket>", the sign stays where it was (dimmed, not pressable) and becomes ▶ at the next refresh; the Job plate still says e.g. "14 min · attempt 2 of 3" and keeps counting; nothing to the right of the words jumps. When the job ends the bar says "Paused by you since …" with no plate, as today. On a phone, tap the dot after pausing: the job's line and "Computer on …" are still under the words.

## Decisions
- **D1 The asked pause keeps the job's readout.** In `factory_status`, a live job's `job_for` and `attempt` are worked out once, before the `asked == "pause"` return, and that return carries them. Nothing else in `Status` changes; `factory_wide_status` already keeps them.
- **D2 The sign keeps its place at the tap.** `base.html`'s tap script disables the sign (`disabled`, `aria-disabled="true"`) instead of removing it; the next poll's bar replaces it as today. The stale-poll guard (f28-01 D1) is unchanged: it reads the poll's fragment, not the page. A disabled sign is dimmed in `factory_dashboard/static/dashboard.css` (`.factory-status .sign:disabled`), from the existing tokens, with no status colour.
- **D3 The tap changes the sentence only.** The script replaces only the words' first text node, so the phone's `.jobline` and `.on` lines stay.
- Builds on F272's `Status` fields and f28-01's tap script; adds no mechanism, removes nothing.
- **No mock-up:** this puts back what F272 drew for a running job; nothing new shows.

## Before and after
- `/`
- `/planning`

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | pausing-keeps-the-job-plate | D | 2 | | D1 |
| 02 | the-sign-keeps-its-place | D | 3 | | D2, D3 |
