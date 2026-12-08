# F364 review: Plant buttons stay switched off until the box has words

- **Status:** done, signed off by the owner on 2026-12-08.

**Status:** review round 1 done. The review found 2 blocking and 2 should-fix problems and fixed them all itself; ready for sign-off.

### 1. What changed
- On `/planning`, Plant and ask the lead, Plant and build and Plant are switched off (dashed, grey) until the Plant box holds a letter. They switch off again when you empty the box or after a plant.
- Try again on a refused note fills the box and switches the buttons on.
- Every switched-off button has the same look. A review's idea plate now greys its Plant and build too when you empty its box under Edit first.
- Differs from the mock-up in the after pictures: Plant and build stayed lit on the empty box. The review fixed that and the tests now check it, but the pictures were taken before the fix.

### 2. How to test it yourself
1. On your phone, open Planning. All three Plant buttons are dashed and grey, Plant and build too, with a grey stripe.
2. Type a few spaces: they stay off. Type a letter: all three light up. Empty the box: they go grey again.
3. Plant something with Plant. The box comes back empty and the buttons are grey.
4. On a card's thread with a review's ideas, press Edit first and empty the box. All three Plant buttons go dashed and grey.

### 3. Done when, as of now
- **Met:** on `/planning`, with the box empty or holding only spaces, the three Plant buttons are disabled and drawn dashed and grey. Plant and build was drawn lit until the review's fix.
- **Met:** typing a letter enables all three; emptying the box disables them again.
- **Met:** Try again on a refused note fills the box and the buttons are enabled.
- **Met:** after a plant the redrawn box is empty and its buttons disabled.
- **Your check:** a disabled Plant and build shows its stripe in the rules' ink, not the hazard yellow, on the Plant box and on an idea plate (steps 1 and 4).

### 5. Decisions made along the way
- **The switched-off rule weighs three classes (`.btn:is(.go, .build, .plain):disabled`).** A plain `.btn:disabled` lost to `.btn.build` on the Plant box and to the idea plate's `.idea .btn`, which wipes the border. Moving the rule lower would have worked until the next rule was added below it. *The review.*

### 6. What next
- **Factory:**
  > Simpler: in factory_dashboard/static/dashboard.css, drop `.idea .btn.solid` and `.idea .btn.line`, which no template uses any more, and `.btn.first:disabled`, which `.btn:disabled` now covers (about 3 lines).
  > Keep what I've typed in the Plant box when I leave Planning, so a half-written idea is still there, buttons lit, when I come back.

### 8. How the work went
- The local model built every behaviour in one attempt. But its tests only checked that the buttons were disabled, never how they looked. A CSS ordering mistake that left Plant and build lit, and stripped the idea plate's dashed edges, passed every test and only showed in the after pictures. The tests now read the drawn border.

<!-- runner report -->
<!-- /runner report -->
