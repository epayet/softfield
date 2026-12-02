# Milestone F329: A checkpoint should hold back only the reviews of cards…

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-02. Base: git tag `f329-a-checkpoint-should-hold-back-only-start`. Report: [`.softfield/reviews/f329-a-checkpoint-should-hold-back-only.md`](../reviews/f329-a-checkpoint-should-hold-back-only.md).
> Planted by the owner on 2026-12-01.

## Notes
A checkpoint should hold back only the reviews of cards whose merges it covers, and a fast-lane card's own checkpoint should go in the lane with it: F294's review waited all afternoon behind a re-check of F314's tickets.

## What happened (lead, 2026-12-01)
- **12:51:** `f294-04-board-without-directions` (a developer's) merged. `note_merge` queued checkpoint row 1102 with the merging ticket's card as its subject, `f294-this-was-a-suggestion-card-is`, though the merges it held were F314's (`f314-01`, `f314-03`, a Claude re-check after Copilot's stand-in). Claude was limited, so the row parked until 17:20.
- **14:52:** F294's last ticket (`f294-08`) merged; Copilot's pre-review ran at 14:11. F294 is in the fast lane, so `_queue_due_review` queues its review first, held only by "a checkpoint or escalation of its own card" (F242 D2). `_holds_review` reads that from the row's subject, and row 1102's subject said F294: **the review was never queued.**
- **17:38:** F282's ticket removed the re-check (ADR 53), but row 1102 is still open, now on `f308-06`'s merge, still named F294, behind three planner replies and two escalations. F294's review waits for all of them.
- **Two causes:** a checkpoint row is named after whichever merge queued it, not the merges it reads; and a review not in the lane waits for *any* queued checkpoint or escalation, whatever its card. And a checkpoint of a lane card's merges runs with ordinary jobs, after every planner reply.

## Expected outcome
A card's review waits only for a checkpoint that will read one of that card's merges, or for an escalation of its own tickets. A checkpoint that reads a fast-lane card's merges runs in the lane with it. F294 today would have had its review queued at 14:52.

## Done when
- f329-01 is merged, and the next time a checkpoint is queued while another card's review is due, the floor's log shows the review running without waiting for it.

## Decisions
- **D1: due reviews drop their merges at once.** `_queue_due_review` first calls `_drop_covered_merges` (ADR 38 item 1), and when nothing is left in `unchecked` it finishes the open checkpoint row with no job (ADR 38 item 3, applied when the review is due rather than only when the checkpoint starts).
- **D2: a checkpoint holds only the reviews of its merges' cards.** One rule, in `_holds_review`, for every review, in the lane or not: a queued checkpoint holds a card's review when a merge in `state.unchecked` is that card's (`_done_milestone`); an escalation or last attempt when its subject is one of that card's tickets. ⚑ This replaces "no review while any checkpoint or escalation is queued" in `_queue_due_review` and `_runnable_rows`, which F242 D2 kept for reviews outside the lane. Lane reviews are still queued first.
- **D3: the checkpoint row names a card it reads.** Its subject is the full key of a fast-lane card whose merge it reads, else the card of its oldest merge. It is set at enqueue (`note_merge`) and kept up to date where its reason is (`_name_checkpoint`), so Next in line never names a card the checkpoint doesn't read.
- **D4: a lane card's checkpoint goes in the lane.** `dispatch.LANE_KINDS` takes `CHECKPOINT`: with D3's subject, `dispatch.plan`, the round's lane pass (`lane_only` in `work_queue`), `--dry-run` and the Next in line's Fast lane bay (`factory_dashboard/overview.py`, which reads `LANE_KINDS`) all take it with no other change. Its Claude limits stay a checkpoint's: when Claude is held, Copilot stands in and its checkpoint is final (ADR 53).
- **Builds on** ADR 38's `_drop_covered_merges`, F242's `_holds_review` and `LANE_KINDS`, and `_name_checkpoint`. **Removes** the any-support-row hold on reviews (D2). Nothing new: no table, setting or job kind.
- **No ADR:** it brings the runner in line with ADR 38 (a review never waits for a checkpoint of its own merges) and ADR 35 item 2 (a lane ticket's own work goes with it).
- **No mock-up:** a checkpoint row joins the Fast lane bay that is already drawn (`.softfield/cards/f172-mockup/goes-first.html`) and holds reviews and escalations today.

## Plan
- `f329-01-checkpoint-holds-its-own-cards` (lead, `runner/` is protected: D1–D4).
