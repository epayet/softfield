# ADR 57: Plant and build: a plan the owner trusts is approved on its own

- **Status:** Accepted (by the owner, 2026-12-01)
- **Date:** 2026-11-30
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 20](20-planning-room.md)'s rule that nothing reaches the queue without the owner's approval (also quoted in [ADR 29](29-the-lead-looks-at-a-blocked-ticket.md)'s alternatives), for plants the owner marks "Plant and build" only. Nothing else changes: who accepts an ADR (only the owner), the approval's checks (pre-flight, clashes, drafts only), the board's order, the pause (ADR 54).
- **Evidence:** the owner, 2026-11-30, on F321: "I want to be able to plant and accept plan without asking the lead. Full trust. I plant and it turns into tickets without me accepting, I can still look at that conversation though. From planning myself or suggestions from reviews."

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **A third way to plant, "Plant and build".** On the Planning page's Plant box and on every review's idea plate, beside "Plant and ask the lead" and "Plant". The lead answers it exactly as for "Plant and ask the lead"; then the runner approves the plan on its own, through the same `approve_plan` request the Approve button sends, so every check the approval makes still holds.
2. **It holds for the owner when the plan needs them.** The plan is not approved on its own, and waits on the desk as today with the reason, when the reply drafts an ADR (only the owner accepts one: lead.md's Authority), asks the owner a question, is a repeat of another card (a `merge`), has nothing on its plan branch, or the approval is refused (a ticket failing pre-flight, a clash with main). The owner's list of what they're asked for (ADRs, security, privacy, data loss, architecture, sign-off) is unchanged: on those the lead drafts an ADR, and the plan holds.
3. **Trust covers the first reply only.** A later message on the thread, a blocked ticket's look (ADR 29) or a `replan` waits for the owner's Approve as today.
4. **The conversation stays readable.** The thread shows the lead's reply as for any plant, and says it was "Planted to build", approved on its own (when) or held for you (why). An approval on its own puts nothing on the desk; a notification says it happened. A hold puts the usual "your answers are wanted" item there, with its reason.
   - **Amended by the owner, 2026-12-27 (F470):** an approval on its own sends no notification; a refused one does.
5. **The lead decides alone on such a plant.** The planner brief for a "Plant and build" message says the owner won't read the plan before it runs: no `question` points, every open choice settled with the lead's recommendation and said as a point; mock-ups still drawn (F72), as the picture the tickets build and the review compares.
6. **It joins the line last**, as any approved plan (F222 D2). The owner drags it up the board to go sooner.

## Alternatives turned down
- **No lead at all (the owner's words go straight into a ticket):** a ticket needs files, context and Done-when that only the lead's reading of the code gives; a rough note would fail pre-flight or build the wrong thing.
- **Approve everything, ADRs too:** lead.md lets only the owner accept an ADR, and ADRs are where security, privacy, data loss and architecture land. Trusting them away would mean the owner learns of an architecture change in a review.
- **A setting that turns every "Plant and ask the lead" into a build:** the owner wants the choice per idea ("I want another one").

## Consequences
- More work reaches the queue unseen. It already holds 156 ready tickets (about 125 hours at 48 minutes each), so a built plant often waits days: approving it on its own saves the owner a tap, not time on the line.
- A mock-up may be built without the owner seeing it first; the milestone review's before and after pictures are the check.
- Costs the same as "Plant and ask the lead": one planner job on Opus. No new job, table or page.
