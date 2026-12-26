# Milestone F448: A refused press on a proposal says it didn't go through, and why

> **State:** ready · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
When the runner refuses a press on a proposal (Plant it, Approve plan, Accept), the proposal shows 'Didn't go through' with the runner's reason, instead of quietly turning back into an open proposal: three seeds on F303 were refused on 2026-11-26 and nothing said so.

1. Only presses with no words of yours: A refused note already shows on the desk (F31, Proposals close the loop). This covers the presses that carry no words, which show nowhere today.

## Expected outcome
When the runner refuses Approve plan, Approve first, Accept ADR, Plant it, a merge's Approve or Reject, the proposal says "didn't go through" with the runner's reason, on its own page, on the card's thread and in the card's box on the desk. One tap sends the reason to the lead.

## Done when
- A refused press shows a red plate above the proposal's buttons, with the press's name, the reason and when you pressed; the buttons are back without a reload.
- The card's thread shows the same reason under its steps, and the step says "didn't go through".
- The card's box on the desk names the press and gives the reason.
- "Send the reason to the lead" sends the proposal back with the runner's words.
- All of it goes once you press again, send it back or reject it, or the lead proposes anew.

## How to test
Nothing can be refused on purpose from the dashboard, so the tests draw each page with a refused request. If a refusal happens, its proposal, thread and desk box show the plate.

## What the code and the database say (2026-12-26)
- **How often:** of 683 finished presses (approve, accept, reject, plant a seed), 95 were refused: 80 of 236 in October, 15 of 195 in November, none of 252 in December. The last was the three seeds of 26 November. October's were mostly tickets failing pre-flight and merges already done, pressed three or four times each.
- **One place says it already:** the proposal's page ends its dock with a grey "The runner said: …" (`#review-status` in `factory_dashboard/templates/proposal.html`, from `Standing.said`). The card's notes say "nowhere": true of the desk and the thread, and of F303's seeds, whose requests named the general thread, so no page matched them. f303-05 fixed that.
- **The open page stays stuck:** a press puts `on-its-way` on `#actions`, which hides the buttons. When the poll brings the refusal, only `#review-status` changes, so the page still says "On its way" until a reload.
- **Why it turns back:** `proposal_state` in `runner/planner.py` skips a refused request, so the state is `open` again. `proposal_requests` keeps it, which is all this card needs: no runner change.
- **Held builds are apart:** an `approve_plan` valued `build` or `build-first` is the runner's own press, and its refusal already shows as "held for you" (`_build_plate`). F450, Approve a plan with a note, adds a third such value.

## Decisions
- **D1 One rule, one function:** `refused_press(proposal, card, requests)` in `factory_dashboard/coming.py`, which both `planning.py` and `thread_proposals.py` import. It returns the press's name, the runner's reason and when it was pressed, or None. It reads `proposal_requests`: the proposal is `open` and its latest request is done, refused, and carries none of the owner's words (those are the desk's "Didn't go through", F31 D9). An `approve_plan` counts only with no value or the value `first`: any other is the runner's own. A cancelled seed isn't a refusal.
- **D2 The names** are the buttons': "Approve plan", "Approve first", "Accept ADR", "Plant it", "Approve" (a merge) and "Reject".
- **D3 No Dismiss, nothing stored:** it leaves when the owner presses again, sends back or rejects, or when the lead's next reply replaces the proposals. While the owner's message waits for the lead, "being revised" shows in its place.
- **D4 One look:** `.press-refused`, a plate with a `--fail` edge, in the three places. It is a real failure, so the status colour is right.
- **D5 Send the reason to the lead** is a `send_back` with no comments, as Refresh against main is. The page leaves it out when it says the plan clashes with main: Refresh is that fix.
- **D6 The desk:** the line sits in the card's own box, so a card keeps one box. It covers "Approve the lead's fix" on a blocked ticket too: its replan is in that card's box.
- **Builds on:** `proposal_requests`, `Standing`, the card's steps strip and the desk box. **Makes removable:** the grey "The runner said" line for an open proposal, removed in f448-01.
- **Not here:** Sign off already says its refusal; a phone notification, with none refused in December.

## Before and after
- `/planning`
- `/planning/f449`

Both look as today unless something is refused when the pictures are taken. The picture to compare with is [`f448-mockup/didnt-go-through.html`](f448-mockup/didnt-go-through.html).

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | refused-press-on-its-page | D | 5 | – | D1 to D4 on the proposal's page |
| 02 | send-the-reason-to-the-lead | D | 3 | 01 | D5 |
| 03 | refused-press-on-the-thread | D | 4 | 01 | the step and the reason under the strip |
| 04 | refused-press-on-the-desk | D | 5 | 01 | D6 |
