# Review: F324 The Planning page loads in about a second on softfield, however much it grows

- **Status:** done, signed off by the owner on 2026-12-24.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- Softfield's Planning page now answers in about 0.35 s, a card's page in 0.32 s and the Board in 0.28 s. They took roughly 1.5 s, 1.4 s and 0.8 s this morning, by a rougher measure.
- An open Planning tab used to keep the dashboard busy all the time: about 5 s of work every 5 s. By the same sum it is now about 0.6 s, so other pages no longer wait behind it.
- The refresh every page but the Overview runs every 5 s now builds only the top bar and the phone notices (0.21 s).
- Nothing should look different: the same cards, desk, counts and lists.

### 2. How to test it yourself
1. Open Planning for softfield on the laptop and the phone at once: each appears in about a second or less.
2. Open a card from the desk, then the Board: the same, and the Planning tab shows the same number on each page.
3. With Planning open on the laptop, plant an idea from the phone: it shows in Coming on the laptop within about 5 s, and leaves once the runner has planted it.
4. Leave the dashboard open in a background tab, with notifications allowed, until the lead next answers you: the notification still comes.

### 3. Done when, as of now
- **Met:** f324-01 to f324-05 are merged, and f324-06, which fixed the checkpoint's finding.
- **Met:** the card's "Measured after" has every page of "Measured before", on the live database; the review added the last one, the new refresh.
- **Your check:** the pages feel quick on the laptop and the phone together. The times above are the dashboard's answer only, without the network or the drawing.
- **Your check:** a phone notification still comes. Tests show the new refresh carries the same notices as the old one, but no real phone was tried.

### 5. Decisions made along the way
- **A searched Board builds one board, not two.** The plan built the whole board again for the Planning number; it isn't needed, as the number doesn't come from the board. The review kept this and added a test. *The developer, on f324-02.*
- **The new refresh still reads the running jobs and the queue.** The plan wanted it without the queue, but the notices about a stopped or idle runner are worded from it. *The lead, on f324-04.*
- **An open card's page still reads itself whole every 5 s.** At 0.32 s it doesn't need a lighter way. *The lead, on f324-04.*

### 6. What next
- **Factory:**
  > Time the Planning, Board, Overview and card pages once a day on the live database, and show the times in the weekly report with a warning when one passes a second, so I hear that a page is getting slow before I feel it.
  > Give the review's test command four workers (`-n 4`) and run the runner and dashboard tests as two commands side by side: in F324's review all 5,460 finished in under 2 minutes, where one plain run takes 10 and hits the limit on one command. It may be all bug-06 needs.
  > Simpler: in factory_dashboard/planning.py, archived() and set_aside() each read and build the whole archived list to keep their part of it; build it once and split it in two, about 15 lines less and half the work on every Planning refresh.

### 8. How the work went
- The checkpoint paid for itself: it saw that Coming could no longer appear or leave by itself, which the ticket had asked for and the tests didn't try. The fix ticket passed at the first attempt.
- The two tests of "one desk per page" on the card pages never looked where the second desk was built, though their ticket said where. The gate that runs new tests on the old code let them through: they did fail there, but only because a name they replace didn't exist yet. The review fixed both.
  > Remember (engineering): A new test must fail for the reason it was written, not because a name is missing in the old code: undo only the line that makes the change and watch the test fail, or it can pass while the fault is still there.

### 9. What clogged the factory line
- The plan was approved on 1 December and its first ticket started on 24 December, once you moved the card up. A card about something that slows you on every page can go in the fast lane when you approve it.

<!-- runner report -->
<!-- /runner report -->
