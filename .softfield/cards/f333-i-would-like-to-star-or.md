# Milestone F333: Star the planning threads you care about, and their replies go first

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-22. Base: git tag `f333-i-would-like-to-star-or-start`. Report: [`.softfield/reviews/f333-i-would-like-to-star-or.md`](../reviews/f333-i-would-like-to-star-or.md).
> Planted by the owner on 2026-12-01.

## Notes
I would like to 'star' or something nicely in the theme planning threads, so that i recognise quickly which ones i care about the most. ideally they'd go first when there's a lot of planning queued too. a bit like how you can star emails on gmail, and you have the option to put the starred ones first in line

## Expected outcome
The owner stars the planning threads they care about most, from the desk or the thread itself. A starred thread wears a rose star, sits first in its desk group, and its reply goes before the other replies waiting for the lead. Tickets keep the board's order: a star moves replies, not work.

**Done when.** On a phone, the owner stars a thread on the desk while two replies wait: it shows dashed at once and moves to the top of Your answers wanted; after the runner's next pick, the Factory now tile and the Queue page show its reply first in line; unstarring puts it back in its old place.

## Why this, and its limits
- Replies do wait: on 1 Dec, 21 replies waited 90 min on average, 270 min at most (`work_queue` joined to `jobs`, planner rows). A star moves one reply past the others in that line.
- It can't beat a Claude limit: on 20, 21, 27 and 28 Nov replies waited one to three days for Claude, starred or not.

## Decisions
- **D1. Stored on the thread.** `planner_threads.starred TEXT`: when the owner starred it, NULL when not. A thread row is created when the card has none yet (a seed), as the runner does for a plant. It lives in the metrics database, so the daily backup keeps it; nothing in the repo.
- **D2. The runner's order.** In `dispatch.plan`, the planning rows (`PLANNING` kinds) sort starred first, then as today (`_rank`, `created`, `id`). Only planning rows: tickets, reviews, checkpoints and escalations keep their order, and the fast lane still goes before everything. A starred thread's subject is matched on its short key (`f10#1602` → `f10`). `pick` and `plan` take a `starred` set; `work_queue` and `coming.reply_line` pass the project's starred threads, so the Factory now tile and the Queue page show the same line the runner takes. Within one project only: the round across projects doesn't change.
- **D3. The request.** A new owner request, `star`: subject the card's short key, value `on` or `off`. The runner applies it at its next pick (as every request). Until then the dashboard shows the asked value, dashed (owner.md: "Show what the owner asked for at once"): the effective star is the newest open `star` request's value, else the stored one.
- **D4. The look.** As in `.softfield/cards/f333-mockup/starred-threads.html` (Proposed): a 44 px notched star button beside each conversation row in To sign off and Your answers wanted, and on the thread's head; a starred row gets a rose left edge, a faint rose wash and a "★ Starred" stamp; in each of those two groups starred rows come first under a "★ Starred" rule, then "The rest", each part in today's order. Seeds and Set aside get no star. The Queue page's reply rows show the star. The colour is a new token, `--star` (with `--star-ink`, `--star-wash`, light-theme values too), no agent's and no status's.
- **D5. No "starred first" switch.** Gmail makes it an option; here starred first is always on. The owner can unstar to put a thread back.
- **Builds on and makes removable (ADR 52 item 5):** builds on `planner_threads`, the `owner_requests` path and `dispatch.plan`'s sort. Removes nothing: no mechanism did this before.

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f333-01-star-stored-and-first-in-line | lead | D1, D2, D3 | |
| f333-02-star-on-the-desk-and-thread | developer | D3, D4 | 01 |

## Before and after
- `/planning`
- `/planning/f333`
- `/queue`

## Later
- A starred reply of one project before the other projects' replies, in the round across projects.
