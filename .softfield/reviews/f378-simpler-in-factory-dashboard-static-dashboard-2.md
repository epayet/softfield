# F378 review: Idea plate buttons: drop the rule that repeats .btn and keep their edges

- **Status:** done, signed off by the owner on 2026-12-09.

**Status:** review round 1 done. The review found 2 nits, fixed one itself and left the other as said; ready for sign-off.

### 1. What changed
- On a review's idea plate, Plant and Edit first now have the thin grey edge every plain button has, and Plant and build has its yellow edge, the same as the Plant box on Planning.
- Switched off (an emptied box under Edit first), all three still go dashed and grey. Matches the mock-up.

### 2. How to test it yourself
1. On your phone, open Planning for F364 and scroll to its review's Idea 2: Plant and Edit first have a grey edge, Plant and build a yellow one.
2. Press Edit first and empty the box: all three Plant buttons go dashed and grey.
3. Type a letter: they come back with their edges.

### 3. Done when, as of now
- **Met:** `.idea .btn` is `padding: 0 14px` and nothing else.
- **Met:** a lit Plant on an idea plate has a solid top border and Plant and build's border is the hazard colour; a new browser test checks both, and the live `/planning/f364` shows it.
- **Met:** an emptied box under Edit first still draws all three Plant buttons dashed (the F364 test, unchanged apart from its comment).
- **Met:** neither the comment above `.btn:disabled` nor the test comment speaks of `.idea .btn`'s `border: 0` any more.

### 8. How the work went
- A one-ticket clean-up from a review's `Simpler:` line went through on the first attempt in about 14 minutes; the mock-up made the visible side effect (the edges coming back) a decision rather than a surprise.

<!-- runner report -->
<!-- /runner report -->
