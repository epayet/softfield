# Review: F302, edit a review's idea in its own plate before planting it

- **Status:** done, signed off by the owner on 2026-12-01.

**Status:** round 1 passed; the review added one test itself. Ready for your sign-off.

### 1. What changed
- Each idea plate that can still be planted has a third button, Edit first. It swaps the quote for a box holding exactly what a plant sends (the idea, then "From F290's review."), and the tag says "your words".
- Plant and Plant and ask the lead then plant your words, with the idea still named, so the plate turns Planted and links to the new card as before. An emptied box greys both out; "Put them back" restores the lead's words, which stay shown under the box.
- Matches the mock-up. The after pictures show the closed plate with its three buttons; the open box isn't pictured, and the tests cover it.

### 2. How to test it yourself
1. On your phone, open Planning → F290's thread: idea 1 shows Plant and ask the lead, Plant and Edit first; idea 2 (already F304) shows none.
2. Press Edit first on idea 1: the box opens with the lead's words and "From F290's review.", and the tag says "your words".
3. Clear the box: both Plant buttons grey out. Press Put them back: the words return.
4. Change the words and press Plant: the plate turns "On its way" at once with your words in it.
5. After the runner's next pick, reload: the plate links to the new card, whose note is your words. (F290's idea 1 is the one you already copied into F303 by hand; plant it only if you still want it, or try it on another review.)

### 3. Done when, as of now
- **Met:** a plantable plate shows Edit first beside both Plant buttons; planted and on-its-way plates show none of it.
- **Met:** Edit first replaces the quote with a box holding the plant's exact text, and marks the tag "your words".
- **Met:** either Plant button stores one `plant` request with the box's words and the idea's `ask`, `area` and `from` (the tests compare the whole stored row).
- **Met:** an emptied box disables both Plant buttons; Put them back restores the lead's words.
- **Your check:** "On its way", then "Planted" after a reload. The first is tested; the second relies on the plant still carrying `from`, which the tests check, and on the runner planting it at its next pick.

### 5. Decisions made along the way
- **The box reads the words from the Plant button's own request, not a second copy in the page.** One source for what is planted, so the box can't disagree with what Plant sends. *Lead, f302-01 (escalation).*
- **Each control finds its plate from itself, with no script block in the partial.** A script in the partial runs once per plate, so with two plates a click toggled twice; that sank the developer's attempts. *Lead, f302-01 (escalation).*
- **A test with two plates on one review.** The tests only drew one idea, while real reviews have several; Edit first on one plate must leave its neighbour as it is. *The review.*

### 6. What next
- **Factory:**
  > Simpler: factory_dashboard/templates/_partials/idea.html repeats its "still plantable" condition as `plantable` and as the if/elif/else below it; draw the tag's "your words" from inside one branch and drop the extra set (about 2 lines, and one condition to keep in step).
  > When I plant an idea with my own words, show my words on the planted plate too, so the review's page remembers what I changed and not only what the lead wrote.

### 8. How the work went
- The local model failed three attempts over two days, each with a page-wide script and tests that looked for a button inside a button; the lead's escalation finished it in 7 minutes for $1.33. The lesson is now a developer note: per-plate behaviour lives on each element's own attribute, found with `closest('.idea')`.
- The test fixture drew one idea where real reviews draw several, which is exactly the case that broke; the review added the two-plate test.

### 9. What clogged the factory line
- 3½ days parked (27 Nov 02:52 → 30 Nov 21:24): the direction job started with Claude's weekly use at 99% and hit the weekly limit in 4 seconds. The runner should have held a lead job back at that level rather than start one.

<!-- runner report -->
<!-- runner report -->
