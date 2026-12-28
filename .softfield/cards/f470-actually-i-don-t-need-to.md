# Milestone F470: No notification when a plan I planted to build is approved, only when it's held

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2026-12-28. Base: git tag `f470-actually-i-don-t-need-to-start`. Report: [`.softfield/reviews/f470-actually-i-don-t-need-to.md`](../reviews/f470-actually-i-don-t-need-to.md).
> Planted by the owner on 2026-12-27.

## Notes
Actually I don't need to be notified about a plan I planted to build has been approved

## What happens today (from the code, 2026-12-27)
- **The ping:** when the runner approves a plan planted to build, `_built` in `runner/approvals.py` sends "A plan you planted to build was approved" to the phone (`notify.BUILT`), in the fast lane too. ADR 57 item 4 asked for it. The browser sends nothing: there is no desk item.
- **A plan held after the lead's reply** (an ADR, a question, nothing on the branch) puts an item on the desk and pings "The lead answered you" (the end of `run_planner` in `runner/planner_job.py`).
- **The gap:** a plan whose approval is refused (a ticket failing pre-flight, a clash with main) puts an item on the desk and sends the phone nothing: `_built` returns before the send, and `run_planner` had left the telling to the approval. The same holds for a plan approved with a note.
- **Approved with a note** pings "The plan you approved with a note is queued" (`notify.NOTED`, ADR 67 item 6).

## Expected outcome
- A plan you planted to build is approved without a ping. Its thread and the board still say so.
- When such a plan couldn't be approved and waits for you, the phone says so.

## Done when
- f470-01 merged.
- To test: plant a small idea with "Plant and build". No notification comes when it is approved; its thread says "Approved on its own: you planted it to build", and its tickets are on the board.

## Decisions
- **D1: ⚑ no notification for a plan approved on its own,** in the fast lane or not. This replaces the end of ADR 57 item 4 ("a notification says it happened"), at the owner's word; the ticket adds the amendment line there. The thread's runner line stays.
- **D2: a refused approval notifies.** It opens a desk item, so it sends what that item's kind sends, `notify.item_message(planner.PLANNING, thread)`: "The lead answered you", opening the card's thread. For a plan planted to build and one approved with a note alike. No new words.
- **D3: "The plan you approved with a note is queued" stays** (ADR 67 item 6): the owner named only plans planted to build, and here the lead changed a plan they had read.
- **Builds on:** `_built` and `runner/notify.py`. **Makes removable:** `notify.BUILT` and the `noted` switch of `notify.built_message`, removed in the same ticket.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | built-plan-sends-nothing | L | 2 | – | D1, D2: `_built` in `runner/approvals.py`, `runner/notify.py`, ADR 57's amendment line |

The lead's: `runner/` is protected.
