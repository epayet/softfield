# F329: A checkpoint should hold back only the reviews of cards…

The planning thread behind F329's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 17:38

> A checkpoint should hold back only the reviews of cards whose merges it covers, and a fast-lane card's own checkpoint should go in the lane with it: F294's review waited all afternoon behind a re-check of F314's tickets.

## The lead, 2026-12-01 17:53

> I traced why F294's review waited and drafted the fix: one lead ticket, with the card doc on `plan/f329`. It isn't queued until you approve it.
>
> 1. **Why F294's review never started**: At 12:51, F294's ticket f294-04 merged and the runner queued a checkpoint named after F294, because that merge triggered it. But the merges it held were F314's (Claude's re-check of Copilot's work on f314-01 and f314-03), and it was parked until 17:20 for Claude's limit. At 14:52 F294's last ticket merged. Because F294 is in the fast lane, its review only waits for a checkpoint of its own card, and the runner decides that from the checkpoint's name. The name said F294, so the review was never queued. The F314 merges had nothing to do with F294.
>    Action: Fixed by the plan below (points 3 and 4).
> 2. **F294, Better routing for hard tickets, is still waiting now**: F282's ticket removed the re-check at 17:38, but that checkpoint is still queued, still named after F294. It now holds only F308's f308-06. It runs after three planner replies and two escalations, and then F294's review gets queued. Claude is back, so that should be within about an hour, with nothing for you to do. I can't move it from a planning job.
>    Action: Nothing: it clears on its own. If F294's review hasn't started by tonight, tell me here.
> 3. **A review waits only for checkpoints that read its card's merges**: Two changes. First, when a card's review becomes due, its merges leave the checkpoint's list straight away, not only when the checkpoint starts (ADR 38 already says the review reads them in full). If nothing is left, the checkpoint is closed without running. Second, every review, in the fast lane or not, waits only for a checkpoint that still holds one of its card's merges, or for an escalation of one of its card's tickets. Today a review outside the fast lane waits for any queued checkpoint or escalation, whatever its card. That rule goes, which changes F242's decision D2 (F242, A fast-lane card's review goes in the fast lane).
>    Action: Ticket f329-01 (lead: runner/ is protected).
> 4. **A fast-lane card's checkpoint goes in the lane**: A checkpoint takes the name of a card whose merges it actually reads: a fast-lane card's if it holds one, else the card of its oldest merge. The name is kept up to date as merges come in. A checkpoint named after a fast-lane card then runs in the lane, before planner replies, in the runner's own order and on Next in line's Fast lane bay. When Claude is limited, Copilot still does that checkpoint and its result is final (ADR 53).
>    Action: Same ticket f329-01.
> 5. **I went a step further than your note**: You asked that a checkpoint hold back only the reviews of the cards whose merges it covers. With point 3, a review that is due takes its own merges out of the checkpoint first, so in practice a checkpoint never holds back a due review. ADR 38 already says that checkpoint would be wasted, because the review reads those merges in full on Opus. The one cost: a lane checkpoint, a minute on Sonnet or Copilot, now goes before planner replies.
>    Action: Nothing, unless you want checkpoints to keep holding back their own card's review.
> 6. **No mock-up**: Nothing new is drawn. A checkpoint row just joins the Fast lane bay on Next in line, which already holds reviews and escalations (drawn in F172's mock-up, goes-first.html).
>    Action: Ask here if you want a picture anyway.
>
> Proposals:
> - F329: A checkpoint holds back only its own cards' reviews, and a lane card's goes in the lane (plan)
