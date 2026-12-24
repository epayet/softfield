# Milestone F324: The Planning page loads in about a second on softfield, however much it grows

> **State:** ready · **Area:** factory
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
- **Not measured yet:** `softfield look page` gives no time, and timing it from the outside includes the command's start-up. f324-01 adds the time and measures before anything changes.

## Outcome
Softfield's Planning and Board pages appear in about a second, as coucou's do, however many threads, requests and projects the factory grows to, and an open tab of any page no longer keeps the dashboard busy. Nothing on any page changes, the phone notifications included.

## Done when
- f324-01 to f324-04 merged.
- To test: open Planning and Board on softfield, on the laptop and the phone at once. Each appears in about a second, with the same cards, desk, counts and lists as before; they keep updating every 5 s, and a phone notification still comes when something new waits for you.
- The card's "Measured after" section gives the same figures as "Measured before", on the live database.

## Decisions
- **D1: `look page` says how long the page took** (f324-01): one last line, `(answered in 1.23 s)`, timed around the app's answer only, so the command's start-up isn't in it. It builds on `runner/look.py`'s `page`; it makes F228's clock-before-and-after trick unnecessary for later measures.
- **D2: one desk per page.** `planning()` passes its count to `render` as `planning_count` (`len(waiting_for_you(groups))`), the way the Overview already does (F228 D4), so `top_bar` builds no second desk and no second floor.
- **D3: one poller.** `#live-desk` alone fetches `/planning` every 5 s and also swaps the Coming part through its `hx-select-oob` list, which already carries `#factory-now` and `#lead-window`. `#live-desk-coming` loses its own poll. Coming must still appear and disappear as plants come and go, as today.
- **D4: the requests are read once per desk.** The owner's requests of the project are read once, their times parsed once, and handed to `_listed`, `_put_aside` and `_latest` (an optional argument; read as today when missing, so the runner's own callers don't change). No cache and nothing kept between requests, so nothing can go stale (as F228 D3).
- **D5: an index on `planner_messages (thread_id)`**, a new migration after F228's (f228-03 adds the one before it). It only speeds up reads.
- **D6: the Board hands its board to the top bar.** `board_page` builds the floor from the board it already built (`live_line(..., cards=)`), then the desk from that floor (`desk(..., line=)`), and passes `planning_count` as D2 does. With a search or a kind narrowing the board, it builds the whole board once for this, not twice.
- **D7: a light poll for the top bar** (replaces, owner 2026-12-01, this card's earlier "left to F228"; F228 has only its indexes left). A new `/live/bar` draws only what `base.html`'s poll keeps: the Planning tab's count, the status and `#live-facts` (notices, all done), built without boards, Now or the queue. `base.html`'s `#live-poll` asks for it; the Overview's own poll keeps `/live`. It builds on `_live_context`'s notices and `top_bar`; it makes `#live-facts` and the Planning tab removable from `_partials/live.html` once nothing else selects them there (the ticket checks and removes them, or says why they stay).
- **Tests count, they don't time** (as F228): they count desks, boards, floors and request reads per page; f324-01 and f324-04 measure the real times.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | look-page-says-how-long | L | 2 | – | D1, Measured before (`runner/` is protected) |
| 02 | one-desk-one-poll | D | 3 | 01 | D2, D3, D6 |
| 03 | requests-read-once | L | 3 | 02, f228-03 | D4, D5 (`runner/requests.py`, `runner/metrics.py`) |
| 04 | light-bar-poll | L | 4 | 03 | D7, Measured after (notifications are the owner's; lead, test-first) |

No mock-up: nothing on screen changes.
