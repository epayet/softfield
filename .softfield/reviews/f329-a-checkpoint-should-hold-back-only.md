# Review: F329, a checkpoint holds back only the reviews of its own cards

- **Status:** done, signed off by the owner on 2026-12-02.

**Status:** reviewed, round 1: no blocking or should-fix findings; ready for sign-off.

### 1. What changed
- A card's review no longer waits behind a checkpoint or escalation of another card: only one that reads its own merges, or an escalation or last attempt of its own tickets, holds it. F294's review would have been queued at 14:52 instead of waiting all evening.
- When a review becomes due, its merges leave the checkpoint's list at once; a checkpoint left with nothing to read is closed with no job, and the log says "no checkpoint: F…'s review reads …".
- The checkpoint in Next in line is now named after a card it actually reads (a fast-lane card's first, else its oldest merge's), and renames itself as merges join.
- A checkpoint on a fast-lane card's merges goes in the Fast lane bay, ahead of planner replies, as that card's tickets and review already do.

### 2. How to test it yourself
1. Wait for (or look back at) a moment when a checkpoint is queued while another card's review is due: on the floor's log, the review starts without waiting for the checkpoint.
2. On the dashboard's Next in line, check that a queued checkpoint is named after a card whose tickets it lists in its reason.
3. With a fast-lane card building, after one of its tickets merges and a checkpoint is queued, the checkpoint shows in the Fast lane bay, above any planner reply.
4. When a card's last ticket merges and the checkpoint held only that card's merges, the checkpoint disappears from the queue and the log reads "no checkpoint: F…'s review reads …".

### 3. Done when, as of now
- **Your check:** f329-01 is merged; the floor's log hasn't yet seen a checkpoint queued while another card's review is due (the live queue has no open checkpoint right now, only f279-16's merge waiting for one). The tests cover the case: `test_a_review_out_of_the_lane_is_not_held_by_another_cards_checkpoint_or_escalation`.

### 7. Left for later
- A card marked Fast lane after its checkpoint was queued is only picked up as the checkpoint's name at the next merge or due review, so that checkpoint waits outside the lane meanwhile. Rare and it corrects itself; not worth a run.

### 8. How the work went
- One lead ticket, merged on its first attempt in about 8 minutes; the card's "What happened" timeline with row numbers made the plan and its tests direct to write.

<!-- runner report -->
<!-- runner report -->
