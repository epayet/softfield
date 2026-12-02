# Review: F327, a planted idea plate keeps the words you planted

- **Status:** done, signed off by the owner on 2026-12-02.

**Status:** round 1: one should-fix, fixed by the review; one nit left as it is. The loop stops: ready for your sign-off.

### 1. What changed
- When you plant a review's idea with your own words, its plate now shows your words in full, line breaks kept, tagged "your words", with "The lead wrote: …" (its first 80 characters) underneath. This works while the plant is on its way, once it is planted, and when it is refused.
- On a refused plate, Edit first opens with the words you sent, and Put them back still gives you the lead's words. A plant sent as the lead wrote it, or changed only in spaces, a final full stop or the "From …'s review." line, looks as it did before.
- Matches the mock-up. F290's pictures look the same as before because none of its plants changed the words. The real case is M19's idea 2 (travel-companion), which now shows your words.

### 2. How to test it yourself
1. On your phone, open travel-companion's M19 thread in Planning. Idea 2 should say "your words", show your "Or maybe part of doctor, or is that too early?", and show "The lead wrote: …" under it.
2. Check that its quote no longer has "From M19's review." in the middle. The review fixed this; it shows once this is merged.
3. Open F290's thread. Both plates should read exactly as before.
4. On any review with an unplanted idea, press Edit first, add a line of your own and press Plant. After a reload, the plate should be on its way with your words and the lead's line under them.

### 3. Done when, as of now
- **Met:** a planted plate with changed words quotes them in full with their line breaks, tagged "your words", with "The lead wrote: …" under them (test_thread.py, and M19's idea 2 on the live page).
- **Met:** the same holds on a plate that is on its way (the page is drawn from the database, so it survives a reload) and on a refused one, whose Edit first opens with the words sent (a browser test).
- **Met:** a plant that is unchanged, or changed only in spaces, a final full stop or the source line's dots, draws the plate byte for byte as before (a test compares the whole section).
- **Your check:** step 1 above, on your phone.

### 5. Decisions made along the way
- **The "From …'s review." line comes off wherever it stands, not only at the end.** You wrote on after it on M19's idea 2, and the plate showed the line in the middle of your words, which D3 leaves off. *The review.*
- **A refused plate's Edit first adds the source line back at the end.** Your words then go out to the new card the same way the lead's plant sends them. *Lead, f327-01 (escalation).*

### 6. What next
- **Factory:** The plate now shows your words. The next gap is that a card planted from your words doesn't say which parts came from you and which from the lead.
  > When a review idea is planted with my own words, the new card's notes should show the lead's original line under mine, so its planner sees what I changed.

### 8. How the work went
- Qwen read the same four files for 20 minutes in each of its three attempts, filled about 100k of its 130k-token window, and never made an edit. Opus then did the ticket in 7 minutes for $1.22. The escalation added a note to `.softfield/developer.md` that points at the two functions and tests involved. F338, which you already planted, looks into why attempts read without editing.
- The real record (request 1986) caught a case that the plan's examples and the tests did not have: you wrote on after the source line. Checking against live data was worth doing here.

### 9. What clogged the factory line
- One hour on 1 Dec (18:18–19:20): three local attempts stopped with "no edit after 20 min". F338 covers the fix.

<!-- runner report -->
<!-- /runner report -->
