# ADR 67: Approve with a note: the lead works it in, and the plan is approved without another round

- **Status:** Accepted (by the owner, 2026-12-26)
- **Date:** 2026-12-26
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 57](57-plant-and-build.md) item 3 ("Trust covers the first reply only"), and so [ADR 20](20-planning-room.md)'s rule that the owner approves the plan as it is queued, for a plan the owner approves with a note only. ADR 57 item 2's holds, who accepts an ADR (only the owner), the approval's checks and the pause (ADR 54) don't change.
- **Evidence:** the owner, 2026-12-26, on F450: "I want to be able to approve with a note and I don't want another round of conversation I trust what changes in planning the lead will do with my information". Today a comment or a note on a plan takes Approve away and leaves only Send back. On 2026-12-02 (M14) the owner approved the plan, then sent the note as a separate message: "I've approved the plan but trip places show no photos either (M8) …".

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **A plan can be approved with changes.** On a plan's, a mock-up's or a replan's page, a comment, another option picked or a note offers "Approve with …" beside Send back. The lead works the words into the drafts and the tickets, then the runner approves the plan through the usual `approve_plan` request, so every check still holds.
2. **It holds for the owner as Plant and build does** (ADR 57 item 2): the reply drafts an ADR, asks a question, repeats another card, leaves nothing on the plan branch, or the approval is refused. The desk says why.
3. **The lead decides alone, and changes only what the words ask.** It asks no question. What it can't do as asked, it says as a point. A question in the note is answered on the thread and doesn't stop the approval.
4. **The trust is for that press only.** A later message on the thread waits for Approve as today.
5. **An ADR, a merge and a seed keep today's buttons.** An ADR's words are what the owner accepts, so changed words are read before they count.
6. **It says what happened.** The thread keeps the note, the lead's reply and the line "Approved with your note"; a notification says the tickets are queued. The card isn't marked "planted to build": the owner read its plan.

## Alternatives turned down
- **Approve at once and leave the note on the card for whoever builds it:** no lead job (about $1.44), but the tickets would still say the old thing, and a developer reads its ticket, not the thread.
- **Approve at once, and send the note as a message after:** what happened on M14. The line may start a ticket before the note is worked in.

## Consequences
- Tickets the owner hasn't seen in their last wording reach the queue. The review compares them with the plan and the note.
- It costs the same lead job as Send back and saves the second visit. No new job kind, table or page.
