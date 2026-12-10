# ADR 62: Plant and build in the fast lane

- **Status:** Accepted (by the owner, 2026-12-10)
- **Date:** 2026-12-10
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 57](57-plant-and-build.md) item 6 ("It joins the line last"), for a plant the owner sends to the fast lane only. Builds on [ADR 35](35-a-marked-card-goes-first.md) (a marked card goes first and may use Claude's reserve) and F224's "Approve and go first". Nothing else in ADR 57 changes: the holds of item 2, trust for the first reply only (item 3), the lead deciding alone (item 5).
- **Evidence:** the owner, 2026-12-10, on F380: "I want to be able to plant and build on fast lane so that it goes the fastest in." Today a planted-to-build card joins the board last (ADR 57 item 6), behind 204 ready tickets (about 40 hours at 12 minutes each); the owner then has to open the card and pull its lane lever, and its reply has waited behind the other planning replies first (90 min on average on 1 Dec, F333).

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **A fast lane choice on "Plant and build".** The Plant box gets a Fast lane switch. Planted with it on, the runner approves the plan on its own as ADR 57 says, but as "Approve and go first" (F224): the card goes first on the board, its header gets `**Fast lane:** yes`, and its tickets may use Claude's reserve (ADR 35).
2. **Its reply goes first too.** A fast-lane plant stars its thread (F333) when it is planted, so the lead's reply is the next planning reply written. The owner sees the star and can take it off.
3. **A held plan says it was meant for the lane.** When ADR 57 item 2 holds a built plan for the owner, the desk item says it was planted for the fast lane, and "Approve first" puts it there.
4. **"Ask the lead" in the fast lane too** (owner, 2026-12-10). The switch works under Ask the lead as well: the thread is starred at planting (item 2), so the lead answers it next, and the plan waits for the owner as any asked plan does. Its desk item says it was planted for the fast lane, and "Approve first" puts it there; plain Approve keeps meaning "join the line last". Under "Just plant" there is no lane: nothing runs. A plant value asking for the lane with neither ask nor build is planted as a seed, the lane left out and said in its result line, never refused.

## Settled with the owner
- 2026-12-10: one selector and one send button (mock-up A); the lane on Ask the lead too, item 4.

## Alternatives turned down
- **Build first by default:** every built plant would jump the queue, and the board's order (ADR 45) would mean nothing.
- **The owner pulls the lane lever after the approval:** what they do today; two visits and a wait for the plan, which is what the owner asked to skip.

## Consequences
- Claude's reserve may be spent on a plan nobody read. The holds of ADR 57 item 2 still stop ADRs, questions and refused approvals; the review checks the rest.
- One more fast-lane card ahead of the one already there: the newest goes first (F243's "latest pull wins" when built).
- Costs nothing more: the same planner job, the same approval.
