# Milestone F324: The Planning page loads in about a second on softfield, however much it grows

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f324-the-planning-page-for-softfield-is-start`. Report: [`.softfield/reviews/f324-the-planning-page-for-softfield-is.md`](../reviews/f324-the-planning-page-for-softfield-is.md).
> Planted by the owner on 2026-12-01.

## Notes
the planning page for softfield is really slow to load, are we reaching the limits of using sqlite or is the problem different

### From F418: The planning pages are slow to load again (merged by the lead on 2026-12-24)
The planning pages are slow to load again

What was said on F418's thread:
On 2026-12-24 the owner wrote that the planning pages are slow to load again.
Answered: F324's plan was approved on 2026-12-01 but none of its four tickets has run, so nothing was fixed yet. The double desk and the two 5-second polls are still in the code, and planning messages grew from about 1,470 to 2,145.
The lead recommended moving F324 to the top of the board; its first ticket was at place 23 in the queue.
Still open: whether the owner moves it up. The owner wrote "the planning pages", plural: f324-01 already measures a card's thread page as well as /planning, so check that figure too.

## What happens today (from the code and the live database, 2026-12-01)
- **SQLite isn't the limit.** The metrics database is 15 MB. Softfield's planning data is 284 threads, 1,473 messages (about 0.4 MB of text and 0.7 MB of proposals) and 1,627 requests. SQLite reads that many rows in milliseconds; its real limits (one writer at a time, sizes in the terabytes) are far away.
- **The page does the same work twice.** `planning()` in `factory_dashboard/planning.py` builds the desk for the page, then `render` builds it again for the top bar's count (`top_bar` in `factory_dashboard/app.py`), because the page doesn't hand its count over. Each desk builds the whole factory floor (`_ripe` → `live_line`, which replays every job's trips).
- **The open page rebuilds itself twice every 5 seconds.** `templates/planning.html` has two pollers, `#live-desk-coming` and `#live-desk`, each fetching the whole `/planning` page to keep one part of it. With the top bar's `/live` poll on every page, one open Planning tab asks for about three full builds every 5 s; a phone and a laptop both open double it. The dashboard is one Python process, so a fresh load waits behind those builds.
- **The owner's requests are read and parsed again and again.** `_listed` (twice per desk), `_put_aside` (twice per page: Archived and Set aside) and `_latest` (in `runner/requests.py`, once per open conversation through `_closing`) each read all 1,627 softfield requests and parse their times, for each thread. This grows with every request ever made; coucou has 6.
- **No index on a thread's messages.** Each "latest message of each thread" query looks up `max(id) FROM planner_messages WHERE thread_id = …` with no index on `thread_id`.
- **Board too (owner, 2026-12-01: "it's not just planning that is slow, i think board too").** `/board` builds the board, then the top bar builds the whole desk for its count, and that desk builds the floor, which builds the board a second time (`live_line` → `board`, `factory_dashboard/line.py`). Every page pays that desk on its first paint.
- **Every page polls the whole Overview every 5 s.** `base.html`'s `#live-poll` fetches `/live` on every page (with no `liveIdle` check) to refresh three things: the Planning tab's count, the status and the hidden `#live-facts` with the phone notices. `/live` builds the Overview's whole live part (`_live_context`, `factory_dashboard/overview.py`): every project's board (12 projects), the factory's floor, a desk per project, Now and the queue, then throws most of it away. This is the load an open Board, Planning or any other tab keeps on the dashboard, and it grows with projects and history.
- **Checked again on 2026-12-24, all of it still in the code.** Softfield's part grew: the database has 487 threads, 2,150 messages and 2,832 requests over all projects. Since F384 a hidden tab no longer polls (`base.html`'s `#live-poll` stops on `document.hidden`; notifications look every 30 s instead), so the cost is the tabs on screen.
- **A card's pages too (found 2026-12-24).** `/planning/<card>` (`thread.py`) and a proposal's page (`proposal.py`) each build the desk twice: `desk_trail` for Previous and Next, then the top bar's count. An open card thread also reads its whole page again every 5 s (`readThread` in `templates/thread.html`).
- **More reads of the requests (found 2026-12-24).** The desk also reads them all once per blocked ticket (`get_blocked_info`) and at least once per reviewed ripe card (`_since`, through F406's `card_since_review`).

## Measured before
2026-12-24, about 09:00 UTC, live database, a planner job running. Taken from the outside: one `softfield look page` between two clock queries, less the 0.96 s the same command takes for a small static file (`/static/notify.js`). Rough, to about 0.2 s; one or two runs each.

| Page | Whole command | The page itself, about |
|---|---|---|
| `/planning?project=softfield` | 2.94 s, 2.96 s | 2.0 s |
| `/planning/f324?project=softfield` | 2.91 s, 2.86 s | 1.9 s |
| `/live?project=softfield` | 2.13 s | 1.2 s |
| `/board?project=softfield` | 1.90 s | 0.9 s |
| `/planning?project=coucou` | 1.22 s | 0.3 s |

**Second table (f324-01): 2026-12-24, about 09:09 UTC, live database.** A job was running (f324-01 itself, a lead ticket). Merged by then: none of f324-02, f324-03 or f324-05 (`git log main`).

These are **not** `look page`'s own `(answered in …)` line: during f324-01, `softfield` still ran the code from before it. Taken from the outside, as above but finer: a clock query (`look sql`) before and after each `look page`, the lowest of three runs, less the lowest of three for `/static/notify.js` (1.01 s). Unlike the new line, this also counts turning the page into text, so a long page reads slower than the dashboard answered.

| Page | Lowest run, whole | The page itself, about |
|---|---|---|
| `/planning?project=softfield` | 2.55 s | 1.5 s |
| `/planning?project=coucou` | 1.18 s | 0.2 s |
| `/planning/f324?project=softfield` | 2.45 s | 1.4 s |
| `/board?project=softfield` | 1.78 s | 0.8 s |
| `/board?project=coucou` | 1.14 s | 0.1 s |
| `/tickets?project=softfield` | 6.33 s | 5.3 s |
| `/live?project=softfield` | 1.92 s | 0.9 s |
| `/?project=softfield` | 2.02 s | 1.0 s |

**`/tickets` isn't a light page** (found here): it gives about 130,000 characters of text, every ticket of the project, so its time says nothing about the top bar's cost. How much of the 5.3 s is the dashboard and how much the text conversion isn't known; the new line will tell.

**What it means (worked out, not timed in the browser):** one Planning tab on screen asks for `/planning` twice and `/live` once every 5 s, about 5.2 s of work in each 5 s; a card's thread on screen asks for about 3.1 s. The dashboard is one process, so with one such tab open it hardly rests, and the next page waits on top of its own 2 s.

## Measured after
2026-12-24, about 10:33 UTC, live database, f324-04's own lead job running. Merged by then: f324-01, 02, 03 and 05. Each figure is `look page`'s own `(answered in …)` line, one run each. It times the dashboard's answer only, so it isn't exactly like for like with "Measured before", which was taken from outside and also counted turning the page into text (most of `/tickets`' 5.3 s, as it turns out).

| Page | The page itself | Before, about |
|---|---|---|
| `/planning?project=softfield` | 0.34 s | 1.5 s |
| `/planning?project=coucou` | 0.12 s | 0.2 s |
| `/planning/f324?project=softfield` | 0.32 s | 1.4 s |
| `/board?project=softfield` | 0.27 s | 0.8 s |
| `/board?project=coucou` | 0.10 s | 0.1 s |
| `/tickets?project=softfield` | 0.28 s | 5.3 s |
| `/live?project=softfield` | 0.39 s | 0.9 s |
| `/?project=softfield` | 0.47 s | 1.0 s |
| `/live/bar?project=softfield` | 0.21 s | new; the pages polled `/live`, 0.9 s |

- **`/live/bar`** was measured by the review, about 11:04 UTC, once f324-04 was released. The review's own figures for the others: `/planning` 0.35 s, `/planning/f324` 0.32 s, `/board` 0.28 s, `/live` 0.41 s.
- No page takes over 1 s, so no further fix is proposed, and the card thread's own 5-second read (D8) needs no lighter one.
- **What `/live/bar` still builds** (D7): the running jobs and the queue, because the notices need them (`needs_you` words a stopped runner and an idle one, "N tickets waiting", from them); the desk, for the Planning count; and the floor its ripe cards come from, with no board. No Now.
- **`#live-facts` and the Planning tab stay in `/live`'s answer:** the Overview's own poll takes both from there. `_partials/live.html` includes `_partials/live_bar.html`, so there is one copy of them.

## Outcome
Softfield's Planning, card thread and Board pages appear in about a second, as coucou's do, however many threads, requests and projects the factory grows to, and an open tab of any page no longer keeps the dashboard busy. Nothing on any page changes, the phone notifications included.

## Done when
- f324-01 to f324-05 merged.
- To test: open Planning, a card's thread and Board on softfield, on the laptop and the phone at once. Each appears in about a second, with the same cards, desk, counts and lists as before; they keep updating every 5 s, and a phone notification still comes when something new waits for you.
- The card's "Measured after" section gives the same figures as "Measured before", on the live database.

## Decisions
- **D1: `look page` says how long the page took** (f324-01): one last line, `(answered in 1.23 s)`, timed around the app's answer only, so the command's start-up isn't in it. It builds on `runner/look.py`'s `page`; it makes F228's clock-before-and-after trick unnecessary for later measures.
- **D2: one desk per page.** `planning()` passes its count to `render` as `planning_count` (`len(waiting_for_you(groups))`), the way the Overview already does (F228 D4), so `top_bar` builds no second desk and no second floor.
- **D3: one poller.** `#live-desk` alone fetches `/planning` every 5 s and also swaps the Coming part through its `hx-select-oob` list, which already carries `#factory-now` and `#lead-window`. `#live-desk-coming` loses its own poll. Coming must still appear and disappear as plants come and go, as today.
- **D4: the requests are read once per desk.** The owner's requests of the project are read once, their times parsed once, and handed to `_listed`, `_put_aside` and `_latest` (an optional argument; read as today when missing, so the runner's own callers don't change). No cache and nothing kept between requests, so nothing can go stale (as F228 D3).
- **D5: an index on `planner_messages (thread_id)`**, a new migration after F228's (f228-03 adds the one before it). It only speeds up reads.
- **D6: the Board hands its board to the top bar.** `board_page` builds the floor from the board it already built (`live_line(..., cards=)`), then the desk from that floor (`desk(..., line=)`), and passes `planning_count` as D2 does. With a search or a kind narrowing the board, it builds the whole board once for this, not twice.
- **D7: a light poll for the top bar** (replaces, owner 2026-12-01, this card's earlier "left to F228"; F228 has only its indexes left). A new `/live/bar` draws only what `base.html`'s poll keeps: the Planning tab's count, the status and `#live-facts` (notices, all done), built without boards, Now or the queue. `base.html`'s `#live-poll` asks for it; the Overview's own poll keeps `/live`. It builds on `_live_context`'s notices and `top_bar`; it makes `#live-facts` and the Planning tab removable from `_partials/live.html` once nothing else selects them there (the ticket checks and removes them, or says why they stay).
- **D8: a card's pages build one desk** (2026-12-24). `desk_trail` takes the desk's waiting items instead of building them; the thread and proposal pages build them once and pass `planning_count` as D2 does. The thread's own 5-second read of its page stays: f324-04's figures say whether it needs a lighter one.
- **D9: the developers' tickets don't wait for f324-01** (2026-12-24). Claude's week is over its pace, so lead tickets go only when nothing else can. "Measured before" already has a figure for each page they change, so 02 and 05 can go first; f324-01 only makes later figures exact.
- **Tests count, they don't time** (as F228): they count desks, boards, floors and request reads per page; f324-01 and f324-04 measure the real times.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 02 | one-desk-one-poll | D | 3 | – | D2, D3, D6 |
| 05 | card-pages-one-desk | D | 2 | 02 | D8 |
| 01 | look-page-says-how-long | L | 2 | – | D1, exact figures (`runner/` is protected) |
| 03 | requests-read-once | L | 4 | 02, 05, f228-03 | D4, D5 (`runner/requests.py`, `runner/metrics.py`) |
| 04 | light-bar-poll | L | 4 | 01, 03 | D7, Measured after (notifications are the owner's; lead, test-first) |

No mock-up: nothing on screen changes.
