# Review: F487, Clean-up cards gather five lines instead of three

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
A "Clean-ups from reviews" card now waits for its fifth line before it goes to the lead, and the sixth line starts a new card.
It matches the plan; there was no mock-up.

### 1. What changed
- The third and fourth lines no longer send a clean-up card to be planned: only the fifth does. Cards already sent or planned stay as they are.
- The message a full card sends to its thread now says "This card holds 5 clean-ups from reviews".
- Under "Add to clean-ups", a review's page now says the card goes to the lead "when it holds 5 lines". It still said 3: the plan had missed it, and this review fixed it. The card's pictures were taken after the review.

### 2. How to test it yourself
1. Once this version is live, open F481, Signing a card off also closes its conversation, from the board. Under What next, the first idea's buttons are followed by "when it holds 5 lines".
2. Press "Add to clean-ups" on that idea, if you want it. After the runner's next pick, the open clean-up card, F488, Clean-ups from reviews, holds three lines and is still a seed, with nothing queued for the lead.
3. Go on adding clean-ups you want from other reviews: the fifth line on F488 puts it in the queue for the lead, and the one after starts a new card.

### 3. Done when, as of now
- **Met:** a clean-up card is sent to be planned and built by its fifth line, and the sixth line starts a new card (tests).
- **Your check:** F488, the open clean-up card, goes on gathering up to five. It held two lines at the review and has not been sent, so its third line will be the first real case.
- **Met:** all 7,336 runner and dashboard tests pass, with the lint and type checks.

### 5. Decisions made along the way
- **The sentence on a review's page takes its number from the runner.** The plan said no page named it; now the page and the runner can't disagree when the number changes again. *The review.*

### 6. What next
- **Factory:**
  - Older code in files this card touched:
    > Simpler: `_asked_state` in `factory_dashboard/plates.py` finds the first line that isn't a quote with a loop, a flag and two separate empty checks; one `next(...)` does it, about 10 lines less.
    > Simpler: in `tests/runner/test_planting.py`, `test_a_plant_to_build_queues_its_first_message_with_build` writes out by hand what `_factory` and `_plan_messages`, just below it, already do; call them, about 10 lines less.

### 8. How the work went
- One small lead ticket, right the first time for what it was asked. The plan had looked for the old number and missed "3 lines" on a page, and a test that held those words stayed green. F348, which reads another project's app, had the same gap: its new command was missing from the workflow page. Your line about old wording covers a relaxed rule only:
  > Change (engineering): When you relax a rule, grep every instruction and note for the old wording → When you change a rule, a number or a command, search every page, instruction, note and test for the old wording, in words and in digits, not only the files the plan lists, because what is missed goes on telling people the old thing.

<!-- runner report -->
<!-- /runner report -->
