# Review: F415, Run this now: a row of the queue goes next, once

- **Status:** review stopped after round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- On the Queue page, open any row that can go, of either project, and press Run this now. The job in hand stops within about a minute with its work kept, and your row is the next to start, even before the fast lane.
- It happens once. The board's order doesn't change, and the stopped job is back at its own place, with no attempt lost.
- The press shows at once: the row is dashed and says "Runs next…", Working now says "Skipping…", and On its way lists it. A milestone's review can't be stopped, so then your row waits for it to end, and the line beside the button says so.
- Matches the mock-up, from the page's code and text. The after pictures show only closed rows, which look as before, so the button itself is in no picture.

### 2. How to test it yourself
1. While a developer or the lead works on a ticket, open Queue on your phone and tap a row further down, of the other project if one is listed.
2. Read the line beside Run this now: it names the job it stops. Press it: the row turns dashed and says "Runs next…".
3. Within about a minute that row moves to Working now. When it ends, the stopped ticket goes on at its place with the same attempt number.
4. Open Board: the order is the one you had. In History, the job's reason is "you pressed Run this now".

### 3. Done when, as of now
- **Met:** the row turns dashed and says "Runs next…" at once (browser tests at phone and wide widths, dark and light).
- **Met:** the attempt stops, the named row starts next, of the same project or the other, then the stopped ticket goes on with its attempt number and the board's order is unchanged (a test that runs the real round with two projects and a fast lane).
- **Your check:** the same on the real factory. Nobody has pressed the button yet, and the live queue listed only Softfield's rows during the review.

### 5. Decisions made along the way
- **Copilot's pre-review counts as a job that can't be stopped, and its Skip button is gone.** The runner never stops one, but the page offered Skip on it and would have said Run this now stops it. *The review.*
- **While the job in hand waits for Claude's limit, the line says it can't be stopped.** The plan named only reviews and merges. The runner stops such a job only when its wait ends. *The lead, on f415-02.*

### 6. What next
- **Factory:** a press the runner has to refuse gives no reason on the page, and the button is only on the Queue.
  > When a Run this now can't go after all, the Queue page only drops "Runs next…": show the runner's answer ("it can't go now: waiting on …") on that row until I dismiss it (`open_run_now` in `factory_dashboard/queue.py` reads only open requests).
  > Put Run this now on a ticket's own page and on a card's thread too, for its next ticket that can go, so I can start it from where I'm reading.

### 8. How the work went
- Both tickets passed at the first attempt. The plan asked for tests through the real round with two projects, F381's lesson, and this review found no fault in how the runner picks.
- The one fault was on the page: it keeps its own copy of the runner's rule for which jobs can be stopped, and the copy missed the pre-review. Both kinds are now tested.

<!-- runner report -->
<!-- /runner report -->
