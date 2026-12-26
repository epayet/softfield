# Milestone F314: Copilot's month meter shows its pace, like Claude's week

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f314-if-copilot-has-pacing-logic-it-start`. Report: [`.softfield/reviews/f314-if-copilot-has-pacing-logic-it.md`](../reviews/f314-if-copilot-has-pacing-logic-it.md).
> Planted by the owner on 2026-11-26.

## Notes
if copilot has pacing logic, it should show on the overview page the same way the claude bars have pacing

## Expected outcome
Copilot's month meter on the Overview draws its pace as Claude's week does: today's pace post, the stretch used beyond it striped, the hatched ghost of where it will be at the reset, and the "on pace · today's N%" and "at this rate" words. The page's answer is the runner's own: the post is `allowance.pace_line`, the line `router.stand_in(paced=True)` (Copilot's pre-review of a milestone while Claude is out, ADR 51 item 5) is held to.

**Done when:** with a fresh Copilot reading, the month meter shows the post where the runner's pace line is, the ghost and the "at this rate" line; past the post, a striped stretch and one "Over pace" line saying when pre-reviews may run again; in its last 10%, no post and "last days: Copilot may use the whole month". Claude's meters and the Planning page look as before.

**How to test it:** open `/` on a phone and a wide screen: Copilot's month has a dashed yellow post (today, late in the month, at 100%) and "at this rate: lasts to the reset, about 16% by then". The legend's post and stripe lines say what they mean for each agent.

## Where it stands (2026-11-26)
- Copilot's month (`copilot-auto`, 200 credits, resets on the 1st) is a fixed window in `runner/allowance.py`, paced like Claude's week (ADR 25's margin). Its pace line limits only the pre-review (`runner/review_job.py` `pre_review`, `paced=True`); standing in for a Claude checkpoint uses the whole month (`paced=False`, ADR 16 item 9).
- The page draws none of it: `factory_dashboard/overview.py` `_agent_allowances` computes "at this rate" for Claude only (F61 D5), and `_partials/allowance_bar.html` draws the post only for `Claude`/`seven_day`.
- This month: 13% used on 26 Nov 13:00, about 16% at the reset at this rate. The post sits at 100% from 26 Nov 15:26 (the line runs 1/7 of the window ahead), and the last 10% opens on 28 Nov.

## Copilot's reading stopped (2026-12-01)
The owner: "it says there hasn't been any copilot reading on overview but i'm sure there's been some copilots calls, is it broken?"
- Yes. Copilot ran six times on 1 Dec (jobs 2998, 3041, 3044, 3045, 3050 and 3051: two checkpoints and four pre-reviews, all passed), and none recorded a reading. The last reading is job 2857's, on 26 Nov at 13:00 (13.4%). There were no Copilot jobs between 26 Nov and 1 Dec. The month reset on 1 Dec, so the meter shows "reset since, no new reading".
- The recording path is intact, and `runner/copilot.py` hasn't changed since. So `quota_reading` returned None: its `gh api --method GET /copilot_internal/user` failed, or answered in a shape it doesn't read, and it drops the reason. Most likely cause: the computer restarted on 30 Nov at 16:11, and gh, run by the runner, can no longer read its login. The Copilot CLI keeps its own login, which is why the jobs themselves ran. The other candidate is the endpoint answering differently on the day of the reset. Only a call from the runner's environment can tell (f314-04).
- The cost: with no fresh reading, the runner treats Copilot's month as "plan capacity unknown, used until refused" (the routing reason of all six jobs). So neither the pace line F314 draws nor the cap holds until a reading comes back.
- **The cause (owner, 2026-12-02):** the owner's gh command was broken; they fixed it. Readings are back: 8.7% on 1 Dec at 21:34, resetting on 1 Jan (jobs 3078, 3080 and 3081). Job 3065, at 18:03, was the last one without a reading.
- So nothing is left to diagnose. f314-04 (lead, `runner/` is protected) only makes a failed read say why in the run's notes. f314-05 (developer) changes the meter's words when Copilot ran but wasn't read, so the page shows it next time.

## Decisions
- **D1 One answer, the runner's.** `copilot_pace(conn, now) -> WeekPace | None` in `factory_dashboard/overview.py`, beside `claude_pace`. The month window is built as the runner builds it (`waits.agent_windows`): `waits._windows_from(metrics.latest_readings(conn, "copilot-"), now)`, each `waits._rested(w, metrics.refusals(conn, "copilot-"), now)`, the one named `"month"`, reserve 0. None with no fresh reading or while resting. `allowance.in_sweep` → `"last"` (post None, `until` the reset); else `"over"` when `allowance.answer("copilot", [month], 0.0, now)` (no reserve: the pace line, the question `router.stand_in(paced=True)` asks) refuses, with `until` from `allowance.lead_goes_at(month, 0.0, now)`; else `"on"`. `post` and `pace` as `claude_pace` words them. It reuses `WeekPace`: no new type.
- **D2 "At this rate" for Copilot too.** `_agent_allowances` gives Copilot's month the rate and ghost with length `allowance.MONTH`, on the same fresh-reading rule (F61 D3). This replaces F61 D5 ("Copilot gets no line").
- **D3 No plate for Copilot.** Over pace, its meter gets the striped stretch and one small line, "Over pace: no milestone reading until about …; it still stands in for Claude's checkpoints"; in the last 10%, "last days: Copilot may use the whole month". Copilot holds back no ticket, and the phone keeps F254's height (three windows under 280 px).
- **D4 The template picks each meter's pace.** The overview context gains `"copilot_pace"`. In `_partials/allowance.html`, `wp` is `pace` for Claude's week, `copilot_pace` for Copilot's month, else none, and is passed to `ab.allowance_bar(a, wp)`; the macro draws whatever pace it is given, without its own `Claude`/`seven_day` test (Planning's `allowance_bar(week, pace=pace)` and `allowance_bar(window)` stay correct). `ab.pace_plate` stays Claude's only.
- **D5 The legend** says per agent what the post and the stripe mean (the mock-up's two lines). No new colour or shape: the post, stripe and ghost are the existing ones.
- **Builds on / removable:** builds on `allowance.pace_line`, `allowance.answer`, `allowance.lead_goes_at` and `WeekPace`; adds no table, setting or page. It makes the macro's hard-coded `Claude`/`seven_day` test removable, and removes it in f314-02.

## Tickets
| # | id | who | depends on | what |
|---|----|-----|-----------|------|
| 01 | f314-01-copilot-month-pace | developer | – | D1, D2: `copilot_pace`, Copilot's rate and ghost, in the context |
| 02 | f314-02-copilot-post-on-the-meter | developer | 01 | D3–D5: the post, stripe, words and legend on the Overview |
| 04 | f314-04-copilot-reading-says-why | lead | – | A failed read of Copilot's month says why in the run's notes |
| 05 | f314-05-meter-says-copilot-ran-unread | developer | – | The meter says "Copilot ran N times since, but its usage couldn't be read" |

Mock-up: [`f314-mockup/copilot-pace.html`](f314-mockup/copilot-pace.html).

## Before and after
- `/`
- `/planning`
