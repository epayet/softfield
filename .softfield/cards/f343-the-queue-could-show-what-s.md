# Milestone F343: The queue lights the row being worked on right now

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-05. Base: git tag `f343-the-queue-could-show-what-s-start`. Report: [`.softfield/reviews/f343-the-queue-could-show-what-s.md`](../reviews/f343-the-queue-could-show-what-s.md).
> Planted by the owner on 2026-12-03.

## Notes
the queue could show what's being worked on right now. atm if something is being worked on, it shows that ticket first in queue. its place is fine, a small indicator to say that it's being worked on right now would help

## Today (read in the code, 2026-12-03)
- The queue page (`/queue`) and the Overview's Next in line draw the plan the runner stored at its last pick (`metrics.latest_queue_plan`, built by `factory_dashboard/queue.py` `build`). The pick stores it before the job starts, so the job it chose is row 1 for as long as it runs, with nothing saying so: at 07:47 today row 1 was this very planner job on F343, reading "a job · your message on F343".
- What runs is known elsewhere: `overview.running_jobs` (the top bar's dot and F209's lit card on the board read it), but the queue never asks.

## Expected outcome
On the queue, and on the Overview's Next in line, the row being worked on right now says so at a glance, in its usual place, in the colour of who works on it, and stops saying so once the job ends.

## Done when
- With a job running, its row has a filled "Working now · N min" tag with a lamp, a thick edge and a wash: orange for the lead, blue for a developer, as the top bar's dot.
- A developer's ticket at work also says its attempt; a job whose run waits for Claude's limit shows the edge and a hollow "Waits for Claude until HH:MM" tag, unlit.
- No row is lit when nothing runs, and the mark is gone within 30 s of the job's end, even before the next pick redraws the plan.
- The Overview's Next in line lights the same row the same way.

## How to test
1. With a ticket running, open `/queue` on your phone: its row (usually 1) has the tag, in the top bar dot's colour. Nothing else moved.
2. Open the Overview: Next in line lights the same row.
3. Leave `/queue` open past the job's end: the tag goes within 30 s.
4. While the runner waits for Claude's limit, the row shows the hollow tag with the time.

## Before and after
- `/queue`
- `/`

## Decisions
Mock-up: [`f343-mockup/working-now-row.html`](f343-mockup/working-now-row.html).

Builds on F209's at-work look (the board's card, D1 and D2) and `overview.running_jobs`. It adds no table, setting, job kind or page, so nothing becomes removable.

- **D1 Which row is at work.** The live jobs (`Running.live`) of every project the plan names, read at each render (`overview.running_jobs`). A job with a ticket lights the first row of its project whose subject is that ticket (a ticket row, or an escalation or last-attempt job row). A ticketless job lights the first job row of its project whose kind is the job's role and whose subject's card (before any `#`, as `short_key`) is the job's milestone's short key. One row per live job; a job no row matches lights nothing (the top bar still says it).
- **D2 The shape.** `queue.build(plan, live=())` takes those jobs; `Row` gains `at_work: board.Work | None`, filled as the board fills it (`who` is `developer` when the role is in `line.DEVELOPER_ROLES`, else `lead`; `elapsed`; `attempt`; `waiting_clock`). `queue.live_jobs(conn, projects, now)` returns the live jobs for `build`; the queue page and `overview._queue_plan` both call it. No new type.
- **D3 The look.** As the mock-up: `li.at-work.lead` / `.developer` set `--who` to `--opus` / `--dev`; edge 6 px, a 12% wash and a faint glow; a filled `.now-tag` before the id with a lamp that breathes only without reduced motion. Its words: "Working now · 4 min", plus the attempt as `overview.attempt_words` gives it; waiting: "Waits for Claude until 14:00", hollow and unlit. A job row at work names who works ("the lead", "a developer") instead of "a job". No new colour joins the tokens.
- **D4 Fresh from the jobs, not the plan.** The mark comes from the jobs at render time, so the 30 s refresh of `#queue-live` turns it off once the job ends, while the row itself stays until the next pick stores a new plan (a minute or so, the merge).

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | row-at-work-on-the-queue | D | 4 | – | D1–D4 on `/queue` |
| 02 | belt-row-at-work | D | 2 | 01 | The same tag on the Overview's Next in line |
