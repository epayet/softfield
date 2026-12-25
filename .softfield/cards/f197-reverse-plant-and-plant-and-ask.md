# Milestone F197: Plant and ask the lead comes first and yellow; Plant turns plain

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f197-reverse-plant-and-plant-and-ask-start`. Report: [`.softfield/reviews/f197-reverse-plant-and-plant-and-ask.md`](../reviews/f197-reverse-plant-and-plant-and-ask.md).
> Planted by the owner on 2026-11-02.

## Notes
Reverse plant and 'plant and ask the lead '. Plant without asking should be secondary option not yellow

## Outcome
Wherever the two planting buttons sit together, the yellow one, placed first, asks the lead; the plain one beside it only plants.

## Done when
Reworded on 2026-12-25 for the Plant box as F380 rebuilt it (see the replan below).
- The Plant box on the Planning page opens with "Ask the lead" chosen, first of its three choices, and a yellow "Plant and ask the lead" button. "Just plant" comes last, and its button is outlined, not yellow.
- A review's idea plate shows "Plant and ask the lead" first in yellow and "Plant" last, plain.
- Asking the lead still queues its reply; planting alone still doesn't.

## How to test
1. Open Planning: Ask the lead is already chosen and the send button is yellow. Tap Just plant: the button reads Plant and is outlined.
2. Plant a note with each: Ask the lead queues the lead's reply on its thread; Just plant leaves a seed that waits for you.
3. Open the thread of a reviewed card with an unplanted idea: its plate shows Plant and ask the lead first, in yellow, and Plant last, plain.

## Decisions
- **D1: the same two buttons, swapped** (mock-up `.softfield/cards/f197-mockup/plant-buttons.html`): `#plant-ask` takes `btn go` and goes first, `#plant-only` takes `btn plain`. Ids, words and what each sends stay. This replaces the colours f81-03 gave them. Only the buttons change: the hint keeps its words, in the new order.
- **D2: the idea plate follows** (f197-02): F164's plate is about to be built with the old order, and the weekly report's ideas (f59-04) reuse it. It changes once f164-03 is on main, in F197, as F164's tickets aren't this card's to edit.

## Tickets
- f197-01-plant-box-asks-first (developer)
- f197-02-idea-plate-asks-first (developer, after f164-03-idea-plates-with-plant)
- f197-03-fix-plant-box-asks-first-tests (developer, from a checkpoint): done
- f197-04-fix-plant-box-asks-first-tests (lead, from a checkpoint): set aside, see below

## Replan (lead, 2026-12-25): f197-04 blocked, "the lead ticket changed nothing"
- **What happened:** the job (Sonnet, 36 seconds, $0.27) read the ticket and the page, ran 16 Plant box tests (all passed) and stopped without an edit; its last message in `.softfield/var/runs/20261225-011455/claude-lead-ticket-f197-04-fix-plant-box-asks-first-tests.log` says why. `task/f197-04-…` has no commit of its own.
- **The cause is the ticket:** a checkpoint wrote it on 2026-11-06, about the buttons `#plant-ask` and `#plant-only` and the line beside them. F380 (`b904c1e2`, 2026-12-16) replaced all three with the "Then" choice, one send button and one line per choice (`plantWords` in `planning.html`), and rewrote their tests.
- **What the finding asked, against today's tests:**
  - the `ask` value per button: covered by `test_the_plant_form_posts_a_plant_request` (`test_coming.py`), five cases, on the stored request;
  - the helper line: its bold opening is checked per choice (`test_the_send_button_and_its_line_follow_the_choice`, `test_planning.py`), the rest of the sentence isn't.
- **What the owner asked still holds:** Ask the lead is chosen when the box opens (`test_ask_the_lead_is_chosen_when_the_box_opens`), Just plant's button is outlined (`test_plants_button_is_outlined_not_yellow`), and the idea plate keeps its order (`test_an_idea_plate_puts_plant_and_ask_before_plant_with_the_right_classes`, `test_sheet.py`).
- **The fix:** set aside in `.softfield/tasks/later/`, reworded to the wording gap that is left. Ruled out: running it now, since a test holding five sentences catches little and changes with every rewording. Done when and How to test above now describe the box as it is, or the review would look for buttons that are gone.
- **Then:** a ticket in `later/` isn't part of the build (`due_reviews` in `runner/milestone.py`), so with 01 to 03 done the card is due its review.
