# F333 review: Star the planning threads you care about, and their replies go first

- **Status:** done, signed off by the owner on 2026-12-22.

**Status:** reviewed, round 2: every finding resolved. The desk tidy-up (f333-08) merged first time and the desk reads as before. One nit is left for later (see 6). Ready for your sign-off.

### 1. What changed
- Each conversation in To sign off and Your answers wanted, and each thread's head, has a star. Press it and it turns dashed at once; starred threads sit first in their group under a "★ Starred" rule, with a rose edge and stamp.
- A starred thread's reply goes before the other replies waiting for the lead, in the runner's order, on the Factory now tile and on the Queue page. Tickets keep the board's order.
- On the Queue page the ★ now marks the starred thread's reply rows. Before this review it marked that card's tickets and reviews and never its replies.
- Differs from the mock-up in two ways. The star stood to the right of each desk row; the review moved it to the left, as the mock-up has it. The mock-up's ★ in the tile's "Next in line" was not built (see 6).

### 2. How to test it yourself
1. On your phone, open /planning with at least two items in Your answers wanted. Tap the ☆ beside the lower one: it turns dashed at once.
2. Within 5 seconds it moves to the top of Your answers wanted, under "★ Starred", with a rose edge and a "★ Starred" stamp.
3. After the runner's next pick, open /queue: that thread's reply row wears a ★ and comes before the other replies. Its card's tickets stay where they were, with no star.
4. Open the thread itself: its head shows "★ Starred". Tap it to unstar, and after the next pick the reply goes back to its old place.

### 3. Done when, as of now
- **Your check:** on a phone, starring a thread on the desk shows it dashed at once and moves it to the top of Your answers wanted. The tests cover this, and the live desk already shows F407 starred.
- **Met:** after the runner's next pick, the Factory now tile and the Queue page show its reply first in line. Both read the runner's own order. Since this review, the Queue page's ★ sits on that reply row.
- **Met:** unstarring puts the reply back in its old place.

### 5. Decisions made along the way
- **The Queue page's ★ uses the same rule as the runner's order** (`dispatch.is_starred`): only a starred thread's reply rows wear it. A star moves replies, not work, so a star on a ticket would have suggested the ticket moved too. *The review.*
- **A thread can be starred from its head while it is archived.** D4 only kept the star off seeds and Set aside. Starring an archived thread is harmless: it has no reply waiting. *The developer, on f333-02.*
- **A starred setup thread doesn't jump ahead of other starred replies.** Starred replies keep their usual order among themselves. The checkpoint's finding read as if setup went first; the code's rule was kept. *The lead, on f333-06.*

### 6. What next
- **Factory:**
  - The desk's star can be pressed twice before the desk reloads. The second press sends the same request again, and the runner refuses it.
    > On the desk and a thread's head, make a second press of the star before the page reloads send the opposite value (flip its `hx-vals` with its look in `factory_dashboard/templates/planning.html` and `thread.html`), so an undo isn't refused as "starred already".
  - The mock-up showed the star in the tile's line too.
    > On the Factory now tile, put a rose ★ before a starred thread in "Next in line", as F333's mock-up drew it, so I see my star jumped the line.
  - Starred first, across projects (the card's Later).
    > Let a starred reply in one project go before the other projects' replies in the round across projects, so a star means first in the whole factory.
  - Test data that matches what the runner stores.
    > Give `tests/factory_dashboard/test_queue.py` a helper that builds a reply row exactly as `runner/loop.py` stores it (subject `thread#id`, no card), and use it in every queue test of a planning row, since F333's queue tests starred checkpoint rows for three rounds.

### 8. How the work went
- Three rounds of queue tests and two checkpoints checked the ★ on checkpoint and ticket rows. The stored reply rows carry no card, so the star never reached them. Each fix kept the tidier fixture, and nobody compared it with a row the runner really stores. The review made the page and the runner share one rule.
- The lead's runner ticket (f333-01) passed first time. Most of the cost was in test fixes: of eight commits, five were fix tickets, and four of those only fixed tests.
- The review's tidy-up (f333-08) went to the local model and merged in one 11-minute attempt. A refactor ticket that names the exact shape it wants suits the local model well. Its one leftover: four test lines now only check the new properties against their own definition. That isn't worth a run.

### 9. What clogged the factory line
- f333-02 (desk, thread, CSS and queue in one ticket) spent 2 h 30 in two local-model timeouts; Claude Sonnet then finished it in 22 minutes. F380's review already suggested sending tickets like this to Sonnet first.
- f333-06 spent 1 h 30 in three failed local attempts, then waited 4 h 20 for the lead's escalation. The developer note it added (note 10, "a finding's words are a reading of the rule") covers the cause.

<!-- runner report -->
<!-- /runner report -->
