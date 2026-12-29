# Milestone F481: Signing a card off also closes its conversation when nothing in it waits

> **State:** ready · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
1. What changes: When the runner signs a card off, it also archives the card's conversation if the last message is the lead's and nothing in it waits for the owner. It leaves Your answers wanted, and its "your answers are wanted" notice is cleared.
2. What stays open: A conversation stays on the desk when the lead's last reply asks a question, when a proposal is still open, when a message from the owner waits for the lead, or when the lead replied after Sign off was pressed, since the owner may not have seen that reply.
3. Writing there still works: A new message on a signed-off card opens its conversation again, as today.
4. What was found: On 29 December 2026 F450, Approve a plan with a note, was signed off at 02:38 UTC and stayed under Your answers wanted because of a reply from 02:30. 12 of 369 sign-offs left the conversation open; 6 of those had nothing waiting. In the code, the sign-off (`owner.signoff`, called from `_apply` in `runner/requests.py`) never touches the conversation, and `_answers_wanted` in `factory_dashboard/planning.py` lists every open one whose last message is the lead's. `_close_if_settled` in `runner/threads.py` closes only those that had proposals.
5. Size and neighbour: Probably one small lead ticket in the runner, with no new setting, table or page. F211, Open plans survive a card's closing, handles a plan still open at sign-off: this card must leave those conversations open.

## Expected outcome
After Sign off, a card's conversation leaves the desk by itself when nothing in it waits for the owner. One that still holds a question, an open proposal, an unanswered message or a reply the owner may not have seen stays.

## Done when
- Sign off on a card whose conversation ends with a lead's reply that asks nothing: at the runner's next pick the card is done, and the conversation is under Archived as "signed off · archived N min ago", gone from Your answers wanted and Needs you.
- The conversation stays on the desk when any of D1's five cases holds.
- A new message on the signed-off card opens its conversation again.
- To test: sign off a card you have talked about since its review, then look at `/planning` after the next pick.

## Decisions
- **D1 What keeps it open,** any one of these:
  1. the last message isn't the lead's, or a `planner` job about the thread is still queued;
  2. the last lead message has a point whose `outcome` is `question`, with options or not;
  3. a proposal of the latest set isn't settled (`_latest` and `_settled`, as `_close_if_settled` reads them): open, on its way or sent back, a seed or a merge too;
  4. the last message was written after the owner pressed Sign off (the request's `created`), not after the runner applied it;
  5. the last message is a job's reply that failed or whose block couldn't be read (`job_id` set, `points` NULL): the owner may have to send their message again.
- **D2 It is archived with its own reason, "signed off".** "Approved" would say a plan was approved, and "by you" means the owner closed it: F211, Open plans survive a card's closing, has the lead treat those as closed on purpose. The Archived list prints the reason as stored, so no page changes. No line is added to the conversation.
- **D3 It never fails the sign-off.** The commit and tag are made first; if the closing goes wrong, the request still answers "signed off <key>" and the run log says the conversation stayed open.
- **D4 The dashboard's Sign off only.** `softfield signoff` in a terminal has no press to compare a reply with, and leaves the conversation as it is.
- **D5 What it builds on:** `_latest`, `_settled`, `_resolve_items` in `runner/threads.py`. No new setting, table, request kind or page. It makes nothing removable: `_close_if_settled` closes at an approval, this closes at a sign-off.

## What was found (checked 2026-12-29)
- All 369 sign-offs in the database, both projects: 12 left the conversation open. D1 closes 6 (F450, F303, F203, F162, F135 and travel-companion's M24) and keeps 6: F133 and F51 (the owner's message was last), F219 and travel-companion's F11 (a question), F82 (a question and an open plan), travel-companion's M2 (open proposals).
- No signed-off card has an open conversation today, so there is nothing to clear up once.
- An unanswered memory suggestion doesn't keep a conversation open: `memory.waiting` reads every lead reply, archived or not, so it stays on the Memory page.
- A message sent before Sign off is applied first (requests go oldest first), so it is the last message and case 1 holds. One sent after it opens the conversation again (`_plan_message`).
- F211's f211-02 adds a "kept" state to `_settled`: read through that function, a kept plan counts as settled here too, whichever lands first.
- No mock-up: no page gets a new element, colour or place.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | signoff-closes-the-conversation | lead | 3 | | D1 to D4 |
