# Review: F357, Turn down a review's idea, with an optional reason the next reviews read

- **Status:** reviewed (round 1), waiting for the owner's sign-off.

## Sign-off sheet

### In short
You can turn down a review's idea, with a reason if you like, and every later review reads your last 20 answers before it suggests anything.
It matches its plan and mock-up, after three small fixes by this review.

### 1. What changed
- Every idea you can plant has "Turn down…" under its buttons: an optional "Why not?" box and Turn it down. It is on the thread, the card's page and the weekly report.
- A turned-down idea goes grey and struck, with your reason on top. "Plant after all…" keeps the buttons, and your latest answer counts.
- Reviews now read your last answers, planted or turned down; the weekly report reads the week's turned-down ideas and may suggest one Remember line when a reason repeats.
- You haven't turned an idea down yet, so the after pictures show the new control closed; the turned-down plate was checked by browser tests. Matches the mock-up, now that the thread's heading counts the turned-down ideas.

### 2. How to test it yourself
1. On your phone, open F343's planning thread, then "Ideas from this review". Both ideas are still unanswered.
2. On one you don't want, tap "Turn down…", type a reason and press Turn it down: the plate gets its dashed orange edge at once.
3. After the runner's next pick, reload: the plate is grey, with your reason, and the heading says "1 turned down".
4. Open "Plant after all…" on it: the usual buttons are there. Press one only if you want the idea.
5. After the next Softfield review, read its "What next": nothing in it should repeat what you turned down.

### 3. Done when, as of now
- **Met:** an idea you can plant shows "Turn down…" after its Plant buttons, with the "Why not? (optional)" box and a Turn it down button.
- **Met:** Turn it down marks the plate on its way at once, then leaves one grey plate with your reason and "Plant after all…". The idea's own words stay on it, as in the mock-up, so it is a few lines and not one.
- **Met:** your latest answer to an idea decides its plate, after a reload too, whether you plant after turning down or turn down after a refused plant.
- **Met:** a review's brief lists the project's last 20 answers, newest first: planted, planted in your words, or turned down with its reason. This review's own brief had 20, all planted.
- **Met:** the thread, the card's page and the weekly report show the same plate.
- **Your check:** the first idea you turn down for real reads well on your phone, and the next review takes the hint.

### 5. Decisions made along the way
- **"In your words" shows only for ideas you reworded since 26 December.** The mark comes from F299, built that day; older plants show your words without saying so. Comparing each with its review's text was the other option, and the plan ruled out reading the sheets. *The review.*
- **An answer still waiting for the runner's pick already counts for a review; a refused one doesn't.** You have decided, even if the runner hasn't recorded it yet. *The lead, on f357-03.*
- **The weekly report lists an idea in the week you turned it down, and leaves it out if you planted it since.** Your latest answer counts there too. *The lead, on f357-04.*
- **The Fast lane switch moves into "Plant after all…" with the buttons.** The mock-up was drawn before that switch existed. *The developer, on f357-02.*

### 6. What next
- **Factory:**
  - Ideas you never answered:
    > Give me one page with every review and weekly report idea I haven't answered yet, oldest first, with the same Plant and Turn down… buttons, so I can clear them in one sitting instead of opening each review.
  - Code this card touched:
    > Simpler: in `factory_dashboard/static/idea.js`, `memoryAsk` and `memoryAskSend` build the same quoted line, and `memoryAskSend` closes the box with the same lines as `memoryAskCancel`; share one function for each, about 12 lines less.

### 8. How the work went
- All five tickets' code passed its tests at the first attempt. One was still blocked, because the plan put a function in a file that couldn't import what it needed; a small move fixed it.
- The ticket for the reviews' brief dropped "planted in your words" from the card's own list, and nothing compares a ticket with its card's Done when. The review caught it.

### 9. What clogged the factory line
- f357-03 waited 11 hours between its block and its merge on 26 December, about 5 of them for your approval of the fix. The plan now names where those shared names live.

<!-- runner report -->
<!-- /runner report -->
