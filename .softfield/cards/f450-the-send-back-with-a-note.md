# Milestone F450: Approve a plan with a note, and a note box that works on a phone

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2026-12-29. Base: git tag `f450-the-send-back-with-a-note-start`. Report: [`.softfield/reviews/f450-the-send-back-with-a-note.md`](../reviews/f450-the-send-back-with-a-note.md).
> Planted by the owner on 2026-12-26.

## Notes
The send back with a note on mobile the textbox is kinda broken. Also I want to be able to approve with a note and I don't want another round of conversation I trust what changes in planning the lead will do with my information and plant it after taking my note in consideration

## Expected outcome
On a phone, the note box on a proposal's page can be written in and sent without the keyboard or the edge of the screen hiding its buttons. A plan can be approved with your comments and note: the lead works them in and its tickets are queued, with no second round. Rules: [ADR 67](../adr/67-approve-with-a-note.md).

## Done when
- On a phone, Note… opens a box you can scroll above the keyboard with its buttons, and no button is cut off, whatever the label's length.
- On a plan, a mock-up or a replan, a comment, another option or a note shows "Approve with …" beside "Send back".
- After "Approve with …", the lead's reply is followed by the approval, with nothing on the desk, a notification, and "Approved with your note" on the thread.
- A reply that needs you (an ADR, a question, a refused approval) waits on the desk, saying why.
- Send back works as before, and an ADR's page has no "Approve with …".

## How to test
1. On your phone, open a waiting plan, tap Note…, type three lines and scroll: the buttons come above the keyboard.
2. Press "Approve with a note". The page shows it on its way. After the lead's reply, the card's tickets are in the queue and reflect the note.

## What the code says (2026-12-26)
- **The phone.** `factory_dashboard/static/dashboard.css` keeps `.dock` at `position: sticky; bottom: 0` under 640 px. Android's Chrome lays the keyboard over the page without shrinking it, so a bottom-stuck box has its buttons behind the keyboard, and it grows upwards while typing (`fitBox` in `factory_dashboard/templates/base.html`, up to 60 vh). F308 took the dock out of sticky for "Add a note" for the same reason (`.dock:has(#add-note)`), but not for this box.
- **The cut row.** `.action-buttons` has `overflow: hidden` and wraps only while the note or a fold is open. "Send 2 changes and a note back" with Note and Reject… is wider than a 390 px phone by estimate, so the end is cut once the note is folded.
- **Not reproduced:** both come from reading the code; a planner job can't open a browser. f450-01 reproduces them first. The 390 px tests pass today because a test browser has no keyboard.
- **The approval.** Typing hides Approve (`update()` in `factory_dashboard/templates/proposal.html`). "Plant and build" already does the rest: `planner.builds`, `prompts.PLANNER_BUILD`, `planner_job.build_hold`, then an `approve_plan` valued `build`, applied by `_built` in `runner/requests.py`.
- **`requests.BUILT` can't be reused:** `built_cards` in `factory_dashboard/board.py` marks every card with that line "planted to build".
- **Size:** `runner/requests.py` is already over the 2,000-line limit and listed, so growth passes the check; F445, Split the three runner modules, plans its split. f450-02 adds little there and doesn't wait for it.
- **Cost:** a planner job averaged $1.44 over the 162 since 2026-12-10.

## Decisions
- **D1 The phone box.** Under 640 px, while the note box is open, the dock leaves sticky and sits in the page after the points, as for `#add-note`. Folded, it sticks as today. `.action-buttons` may wrap whenever its buttons don't fit, so nothing is cut.
- **D2 The request.** "Approve with …" posts the `send_back` request with `"approve": true` in its value, beside `text` and `comments`. `_send_back` copies the key into the `plan_message` it queues; `planner.approves(value)` reads it, as `planner.builds` reads `build`. The message starts "I approve your proposal “<title>” (<id>) with these changes." (`planner.APPROVED_WITH_WORDS`).
- **D3 After the reply.** `run_planner` adds `prompts.PLANNER_APPROVED` (ADR 67 item 3) to the brief, then applies `build_hold`. No hold: an `approve_plan` valued `with-note` (`planner.WITH_NOTE`), and no desk item. A hold: a desk item "The lead worked your note into F7: your answers are wanted. · held for you: <reason>" (it starts with `planner.NOTE_ITEM`). When messages for both ways are answered together, "Approve with" wins over `build`.
- **D4 The approval.** `_built` takes `with-note` as plain. Its runner line is `requests.NOTED`, "Approved with your note"; the closing line says "Approved with your note on <date>", which `SETTLED_NOTE` also matches. The notification says "The plan you approved with a note is queued".
- **D5 The buttons.** On plan, mock-up and replan pages, with n comments and/or a note: "Approve with a note", "Approve with 2 changes", "Approve with 2 changes and a note" in Approve's place, then a plain "Send back". It is disabled while Approve plan is (the card's ADR waits). Approve first… stays hidden while there are changes: the card's page has the lane lever. ADR, merge and seed pages keep today's button and labels.
- **D6 What shows meanwhile.** The review page, the thread and the Queue page say "approved with your note", never "sent back". Drawn as [`f450-mockup/approve-with-note.html`](f450-mockup/approve-with-note.html).
- **Builds on:** `send_back`, "Plant and build"'s hold and approval, F308's note box and "what was sent". **Makes removable:** nothing; it adds a key and a value, no table, setting, job kind or page.

## Before and after
- `/planning/f446/proposals/f446-replan-1`, tap "Note…"
- `/planning/f449`

A proposal has to be still open for its Note… to show. F449's was settled before the pictures, so round 1's review named F446's replan instead.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | note-box-above-the-keyboard | D | 3 | – | D1 |
| 02 | approve-with-a-note-in-the-runner | L | 6 | – | D2, D3, D4; nothing visible yet |
| 03 | approve-with-a-note-button | D | 5 | 01, 02, 04 | D5 |
| 04 | pages-say-approved-with-your-note | D | 5 | 02 | D6 |
