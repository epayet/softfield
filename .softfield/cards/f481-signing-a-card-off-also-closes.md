# Milestone F481: Signing a card off also closes its conversation when nothing in it waits

> **State:** idea · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
1. What changes: When the runner signs a card off, it also archives the card's conversation if the last message is the lead's and nothing in it waits for the owner. It leaves Your answers wanted, and its "your answers are wanted" notice is cleared.
2. What stays open: A conversation stays on the desk when the lead's last reply asks a question, when a proposal is still open, when a message from the owner waits for the lead, or when the lead replied after Sign off was pressed, since the owner may not have seen that reply.
3. Writing there still works: A new message on a signed-off card opens its conversation again, as today.
4. What was found: On 29 December 2026 F450, Approve a plan with a note, was signed off at 02:38 UTC and stayed under Your answers wanted because of a reply from 02:30. 12 of 369 sign-offs left the conversation open; 6 of those had nothing waiting. In the code, the sign-off (`owner.signoff`, called from `_apply` in `runner/requests.py`) never touches the conversation, and `_answers_wanted` in `factory_dashboard/planning.py` lists every open one whose last message is the lead's. `_close_if_settled` in `runner/threads.py` closes only those that had proposals.
5. Size and neighbour: Probably one small lead ticket in the runner, with no new setting, table or page. F211, Open plans survive a card's closing, handles a plan still open at sign-off: this card must leave those conversations open.
