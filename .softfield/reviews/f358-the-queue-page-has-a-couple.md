# F358 review: The queue lists everything you sent that the runner's next pick will apply

- **Status:** done, signed off by the owner on 2026-12-08.

**Status:** review round 1 done. The review found 3 blocking and 5 should-fix problems and fixed them all itself; ready for sign-off.

### 1. What changed
- `/queue` has an "On its way" bay above the line: every request you sent that the runner hasn't applied yet, from every project, oldest first. That covers plants, messages, sign-offs, ADRs, archives and the rest, not just the approvals.
- Each row says what you asked in your words ("Plant · I can only edit ideas i've planted but the runner hasn't…") and what the next pick makes of it ("a new card; the lead answers it"). Rows that start work come first, under "Joins the line", marked +.
- An edit or a cancel marks the row it changes ("changed", "cancelling"). Four rows show and the rest fold under "N more on its way". Each row opens where the request lives, in its own project.
- Matches the mock-up. One difference: the bay spans both columns rather than sitting inside the left one, as the mock-up draws it. Today's live data has only one open request, a dead project's "Remove seed", so the pictures show one row. The review now leaves that request out.

### 2. How to test it yourself
1. While a ticket runs, plant an idea and send a message on a card's thread. Open `/queue` on your phone: both are under "Joins the line", with your first words and "the lead answers it".
2. Sign off a card: it shows under "Changes, nothing runs".
3. Edit the planted idea from the Planning page: its row says "changed", and no second row appears.
4. With more than four on their way, open "N more on its way" and wait 30 s: it stays open.
5. After the runner's next pick, the rows are gone and the plant and the message show as planner jobs in Jobs.

### 3. Done when, as of now
- **Met:** every open request from any project shows in the bay, oldest first, until the runner applies it. A forgotten project's requests are left out, because no pick ever applies them.
- **Met:** each row names the request in your words (a plant's first words, a card's key and title) and says what it becomes.
- **Met:** requests that start work come first under "Joins the line", and the rest follow under "Changes, nothing runs".
- **Met:** a change to a plant or a message shows on the row it changes, not as its own row.
- **Your check:** beyond four rows the rest fold under "N more on its way", and the fold stays open across the 30 s refresh (step 4 on your phone).
- **Met:** today's one-line strip and `ORDER_KINDS` are gone.

### 5. Decisions made along the way
- **A plant that doesn't ask the lead reads "a new card, kept as an idea".** This follows the runner's own `planner.asks`, so a plain Plant without `ask` counts too, not only `ask: false` as D2 wrote it. *The review.*
- **A forgotten project's requests are left out of the bay.** No pick applies them, so they would sit there for ever. A "Remove seed" from test-factory-hello has been open since request 495. *The review.*
- **Each row's link carries its project (`?project=`).** The queue is factory-wide, and without the project a request from another project opened the picked project's thread or ticket. *The review.*
- **A message on the General thread reads "Your message on the General thread".** D2's "{key}, {title}" would have printed "GENERAL, General". *The review.*
- **The bay spans both columns above the line.** D4 placed it at the top of the left column, but the mock-up draws it full width. *Developer, f358-02.*

### 6. What next
- **Factory:**
  > When a checkpoint's findings file isn't valid JSON, have the runner run that checkpoint again once instead of passing it with no findings (job 3414 on F358 lost its findings that way, after f358-02's bay had merged).
  > On the queue's On its way bay, let me edit or cancel a plant or a message straight from its row, as the Planning desk already lets me.
  > Show on each On its way row how long ago I sent it, so a request that has waited past a pick stands out.

### 8. How the work went
- The card named the helpers to build on (`owners_words`, `open_changes`, `_card_titles`). The local model rewrote all three, with the bugs those helpers already avoid: plants read "Plant · " with no words, and a "Try again" on a ticket made `/queue` fail. The fix round kept the empty title, and its tests asserted it. So the review rewrote `queue.pending` on the named helpers (about 140 lines fewer) rather than send a second fix ticket.
- The tests' plants were `{"title", "thoughts"}`, but the dashboard sends `{"text", "ask"}`. The review's tests now use values copied from real `owner_requests` rows.

<!-- runner report -->
<!-- /runner report -->
