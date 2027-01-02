# Milestone F480: Planning: no guessed times, and the lead's replies are always read

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f480-the-planning-timing-slider-when-lead-start`. Report: [`.softfield/reviews/f480-the-planning-timing-slider-when-lead.md`](../reviews/f480-the-planning-timing-slider-when-lead.md).
> Planted by the owner on 2026-12-29.

## Notes
The planning timing slider when lead is replying is fake, remove it. Use the same highlighting style of what's being worked on as the planning and the queue

Added on the thread, 2026-12-29: "Generally any time estimate in this page is just noisr".

## Outcome
The Planning page and a card's conversation never guess a time. The reply the lead is writing is marked the way the queue marks its work, and says only how long it has been running.

## What happens today (from the code and the database, 2026-12-29)
- The bar and its minutes come from F84, Coming says which reply the lead is writing, and when each other one comes. `_typical` in `factory_dashboard/coming.py` averages the last 20 finished jobs of the same role and agent; the bar is the time spent over that average.
- The average is a poor guess. Of the last 200 planner replies (since 1 December), the average is 2.4 min, the shortest 0.1 and the longest 10.2, and only 70 were within 30% of the average.
- The same average feeds every "about N min" and "any minute now" of `reply_line` and `_next_reply` (same file): the desk's rows, the conversation's `#waiting` line, the "The factory now" tile's "about N min for all", and the "being revised" words on the Overview's proposals.
- The board (F209) and the queue (F343) mark work with one look: the colour of who works as frame, tint and glow, and a filled tag with a breathing lamp. The desk has its own: `.writing`, `.writing-label`, `.writing-bar`, `.writing-elapsed` in `factory_dashboard/static/dashboard.css`.
- F33, overview now check-all how long, waits in the queue with two tickets that would put the same kind of guess on the Overview, and move `_typical` there. For its jobs the guess is no better: 56 of the last 200 developer jobs were within 30% of their average.

## Done when
- While the lead writes a reply, its row on Planning has the queue's look: orange frame, tint and glow, and the tag "Working now". No bar, and no guess of the time left.
- Its conversation's line at the top has the same look and words.
- Rows in line say their place ("next, after F480's reply", "3rd in line") and no minutes; the tile says "Then 2 replies in line."
- A small fault in the lead's json block no longer costs the owner the points and the buttons: the runner reads it, or asks the lead once to send the reply again.
- To test: write on two cards' conversations, then watch `/planning` and both conversations while the first is answered, on a phone too, in both themes.

## Decisions
- **D1 No guess of a reply's time, anywhere it is said.** `reply_line` and `_next_reply` stop working one out, so the desk, the conversations, the tile and the "being revised" words lose it together. What stays is known, not guessed: "2 min in", the place in line, "after F84's reply", and the time Claude's limit resets.
- **D2 What goes with it:** `_typical`, `_about`, `_TYPICAL`, `_MINUTE`, and `done` and `typical` on `Place`. Nothing else uses them.
- **D3 One look for work going on.** The desk's box and the conversation's line join the queue's rule for `.at-work` and use its `.now-tag` as they are; `.writing`, `.writing-label`, `.writing-bar` and `.writing-elapsed` go. The tag says "Working now", as on the board and the queue. The tile has the tag only, not the frame: the framed row is just under it.
- **D4 The frame wins over the dashes and the star's pink side,** since a row being worked on is no longer waiting; the star's stamp and button still show. A blocked ticket's red left side stays (F471).
- **D5 F33 shows how long, not how long is left** (the owner's choice, proposed): f33-01 stores since when the runner's own work runs, without the `activity_spans` table and `typical_activity`; f33-02 shows "Running for N min" only.
- **D6 Left as it is:** the "Over pace" plate's "lead tickets wait until about <day and time>", which is worked out from the week's pace and its reset, and shows only when the week holds lead tickets.
- **D7 A flagged key point marked `info` is read as `attention`.** Both words are the lead's and only one reading is safe: it needs a look.
- **D8 Any other fault gets one more turn of the same session.** The runner sends the fault back and the lead sends the whole reply again; if that fails too, the first reply shows with its note, as today. One turn only, no edits and no commands, and it never waits for a usage limit. It covers the setup's replies too.
- **D9 Not done:** forcing the shape with a schema (it would tie the planner to one agent's tool), and mending broken JSON by guesswork (a wrong guess could change what the owner approves).

Builds on F343's rule and tag, and for D8 on the repair turn a broken ticket gets (`_repair_ticket`, `runner/lead_job.py`). Makes removable: everything in D2 and the four classes in D3 (f480-02, f480-03).

## Replies that weren't read (owner, on the thread, 2026-12-29: "Bad json again it's the third time, plan a fix for that so it doesn't happen again")
From `planner_messages`: 5 of the lead's 1,539 replies, 3 of them since 15 December.

| When (UTC) | Thread | Job | Fault |
|---|---|---|---|
| 2 Nov | F195 | 1670 | a mock-up with no `key_points` |
| 4 Nov | F195 | 1734 | the same |
| 15 Dec | M17 | 3874 | a trailing comma: not JSON |
| 28 Dec | F453 | 4981 | a key point flagged and `info` |
| 29 Dec | F480 | 5042 | the same |

- The prompt already says "a flagged point is never `info`" (`runner/prompts.py`), and the lead broke it twice in two days: more wording isn't the fix.
- `parse_reply` (`runner/planner.py`) is all or nothing: one fault drops every point, proposal, button and the card's title. The proposal page's `_kind_of` (`factory_dashboard/proposal.py`) is where a point's kind is read for display.
- D7 covers the last two, D8 the first three and faults not met yet.

## Before and after
- `/planning`
- `/planning/f480`

Picture: `.softfield/cards/f480-mockup/working-now.html`. Not opened in a browser when it was drawn. The state only shows while the lead writes a reply, so a picture taken at another moment looks the same before and after.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | f33-says-how-long-only | L | 2 | – | D5: F33's two waiting tickets and its doc |
| 02 | no-guess-of-a-replys-time | D | 3 | – | D1, D2: the words, the bar and the code behind them |
| 03 | working-now-as-on-the-queue | D | 3 | 02 | D3, D4: the look |
| 04 | a-broken-reply-is-asked-again | L | 3 | – | D7, D8: a fault in the lead's block is read or sent back |
