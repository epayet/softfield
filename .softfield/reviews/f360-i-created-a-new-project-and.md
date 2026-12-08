# F360 review: Start it answers where it was pressed

- **Status:** done, signed off by the owner on 2026-12-08.

**Status:** round 1 done; every finding fixed by the review. Waiting for your check on a phone.

### 1. What changed
- Pressing **Start it** now shows a dashed slip under the button ("Sent · name", step 1, on its way). When the runner takes it, within about 5 s, the slip reads **Started** with a link to the first card, the list redraws with the project's real plate, and the form is empty again. No reload.
- A refused start reads **Not started** with the runner's words and a red edge, and the form opens again with your words kept.
- The developer's version never worked on the real page: the done line replaced its own box, the press threw an error, and every real start would have read "Not started". The review rewrote the done handling and tested it through the runner's real answer.
- Matches the mock-up, except that the Started slip stays under Start it (as D1 asks) instead of moving above the emptied form. The after pictures show the page before a press, so the slip isn't in them.

### 2. How to test it yourself
1. On your phone, open Projects and scroll to Start a project.
2. Write a short idea, name it `slip-test`, and press Start it: the dashed "Sent · slip-test" slip shows under the button straight away.
3. Wait a few seconds, with the runner free: the slip reads "Started · slip-test", the list shows slip-test's plate at step 2 with no dashed plate left, and the form is empty and can be pressed again.
4. Press "Answer on its first card →": it opens slip-test's M1. Archive slip-test afterwards.

### 3. Done when, as of now
- **Your check:** on a phone, the slip shows at once, reads "Started" within about 5 s of the runner taking it, the list shows the real plate and the form is empty and enabled. The tests check this in a browser through the request's real poll; the phone is yours.
- **Met:** a start the runner refuses shows "Not started" with the runner's words, and the form opens again with the words kept (tested with the runner's real "is a project already" answer).

### 5. Decisions made along the way
- **The slip is drawn in the page, hidden, with the request line inside it, not cloned from a `<template>`.** The form's own answer replaces what's inside its target, so a cloned slip was wiped the moment it appeared. *The review.*
- **Started or Not started is decided by the list, never by the runner's wording.** The script fetches the page and looks for a project that wasn't listed before the press (D2/D3), so it also works when an order is held unsent: the slip still says Started, and the list waits for your Send. *The review.*
- **A refused slip hides the four setup stations.** Nothing was set up, so a lit "Asked" step would suggest otherwise. *The review.*

### 6. What next
- **Factory:**
  > Add a check that flags a dashboard test firing htmx:afterSwap or a done line by hand, so a request's done path is always tested through its real poll, as F360's tests faked theirs and passed on a page that never worked.

  > When Start it is refused because the name is taken, put the cursor back in the Name box with the runner's words beside it, so I can pick another name at once.

### 8. How the work went
- Three local tickets and a checkpoint passed a feature that never worked on the real page. The tests fired htmx's events by hand with tidier text than the runner writes, so they tested the script's guess, not the page. The review's tests now take the runner's real answer through the request's own poll. Item 6 proposes a check for this.
- The checkpoint saw that the done handling was wrong, but its fix ticket went back to the local model, which added a new error and a wrong text match. A second try at the same JavaScript should have come to the lead (lead.md's "a developer already failed that fix once").

### 9. What clogged the factory line
- f360-02's first attempt ran 75 minutes to a timeout before its second passed: 1 h 42 min of local model time for a fix that didn't work. Fix: send a checkpoint's second fix to the same browser code to the lead (item 8).

<!-- runner report -->
<!-- /runner report -->
