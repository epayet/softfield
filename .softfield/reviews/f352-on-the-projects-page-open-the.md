# F352: Pressing Run on the Projects page opens the app's Logs box by itself

- **Status:** done, signed off by the owner on 2026-12-08.

> **Status:** review round 1 done; the review fixed its three findings itself. Ready for sign-off.

### 1. What changed
- On the Projects page, pressing an app's Run now also opens its Logs box under the row. The button reads "Logs ▾", and the image build's lines appear there within one 5 s refresh, with no other tap.
- If the box is already open, Run leaves it open. Logs still opens and closes it, and Stop and Open never touch it.

### 2. How to test it yourself
1. On your phone, open Projects and find an app that shows "App Stopped" (wardrobe-teller or travel-companion).
2. Press Run once. The box opens under the row at once, and the button beside it reads "Logs ▾".
3. Wait about 5 s: the build's lines ("Building the image", the `#n [web …]` steps) show in the box.
4. Press "Logs ▾": the box closes. Press Stop on a running app: no box opens.

### 3. Done when, as of now
- **Met:** one press of Run shows the box open under that row, its button at "Logs ▾" with `aria-expanded="true"` (browser test).
- **Met:** the build's lines reach the box after one 5 s refresh, without another tap (browser test).
- **Met:** a box already open stays open when Run is pressed; Logs still opens and closes it; only Run carries the attribute, Stop and Open don't (browser and markup tests).
- **Your check:** the same on your phone with a real build (steps 2–3 above).

### 5. Decisions made along the way
- **No second refresh when Run answers.** D3 allowed one if the build came late; the box's own 5 s refresh brings it, so the review removed the developer's extra listener, which never fired anyway. *The review.*

### 6. What next
- **Factory:**
  > Before merging a developer ticket, run its new tests against main without the change and send it back if they still pass, so a test that never presses the thing it is about (f352-01 pressed Logs instead of Run) can't merge as done.
  > When Run opens the Logs box on a phone, scroll it into view, so the build's first lines are on screen without scrolling down to find them.

### 8. How the work went
- The local model's change did nothing: the box was looked up through an attribute Run doesn't have. Its test pressed Logs instead of Run, so every gate passed. The review rewrote the script part and the tests, and checked that the new test fails on the developer's version. The first quoted Factory line proposes making that check part of the gates.

<!-- runner report -->
<!-- /runner report -->
