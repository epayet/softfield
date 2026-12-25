# F197 review: Plant and ask the lead comes first and yellow; Plant turns plain

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** review round 1 done. The review found two should-fix gaps in the tests and fixed both; ready for sign-off.

### In short
Asking the lead now comes first and in yellow wherever you plant; planting without asking comes last and is never yellow.
It matches the plan and the mock-up's order and colours; F380 has since redrawn the Plant box and added Build in between.

### 1. What changed
- The Plant box on Planning opens with Ask the lead chosen, first of three. Its send button is yellow once you type.
- Just plant is last, and its send button is outlined.
- A review's idea plate shows Plant and ask the lead first, in yellow, then Plant and build, then Plant, plain. Edit first comes after them.

### 2. How to test it yourself
1. On your phone, open Planning and type a few words in the Plant box: Ask the lead is already chosen and the send button turns yellow.
2. Tap Just plant: the button reads Plant and is outlined. Send it: the card waits for you and no reply is queued.
3. Send another note with Ask the lead: after the runner's next pick, the lead's reply is queued on its thread.
4. Open F401's thread and look at Ideas from this review: Plant and ask the lead is first and yellow, Plant is plain.

### 3. Done when, as of now
- **Met:** the Plant box opens on Ask the lead, first of its three choices, with a yellow Plant and ask the lead button. Just plant is last and its button is outlined.
- **Met:** a review's idea plate shows Plant and ask the lead first in yellow, and Plant last of the three, plain.
- **Met:** asking the lead still queues its reply; planting alone still doesn't. The tests press send for each choice and read what is stored.
- **Your check:** the colours on your own phone (steps 1, 2 and 4). There are no after pictures, and this review read the live pages as text.

### 5. Decisions made along the way
- **The last test ticket, f197-04, is set aside.** F380 replaced the buttons it was about, and all that is left is checking a whole sentence word for word. *The lead, in the replan of 25 December.*

### 6. What next
- **Factory:**
  - From this review:
    > When I press Try again on a refused note, open the Plant box with the choice I had sent it with (Ask the lead, Build or Just plant, and the fast lane): today it always opens on Ask the lead, so a note I meant to keep quiet goes to the lead (`factory_dashboard/templates/planning.html`).
  - Older code in the files it touched:
    > Simpler: in tests/factory_dashboard/test_planning.py, merge the four tests of the Plant box as it opens (the send button's words, its class, its line and the lane switch off) into one that reads the page once, about 25 lines less.

### 7. Left for later
- f197-04, set aside: bring it back only if a wrong line ever shows under the send button.

### 8. How the work went
- The lead's plan asked whether the yellow button would change your habit. Of the plants that recorded a choice, 111 of 178 asked the lead or went to build in October, 149 of 158 in November and 159 of 171 so far in December. The buttons swapped on 6 November; the numbers don't say the swap is the cause.
- The checkpoint's point about loose class checks was fixed in the Plant box's tests, then the same loose check was written for the idea plate 11 days later and its checkpoint passed it. The review tightened it.

### 9. What clogged the factory line
- f197-04 waited from 6 November to 25 December, by when F380 had removed what it was about. The lead's reply of 25 December on this card's thread has the fix, ready to plant: a plan that removes something searches the waiting tickets for its name.

<!-- runner report -->
<!-- /runner report -->
