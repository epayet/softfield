# F298 review: History: what ran, card by card, with the meter and the reason at each pick

**Status:** round 1: two fixes are with the developers (f298-08, the start plates; f298-09, a tidy-up). Not ready for sign-off yet.

### 1. What changed
- A new page, History, tells the night card by card, newest first: every job in order, who ran it, why that agent, what came of it, how long and how much. It takes the Timeline's place in the menu, and old Timeline links land on it.
- Play steps through the jobs oldest first, opens the card each is in and rings it. Before this review it played a night in the wrong order after midnight, and the page opened scrolled halfway down.
- While you were away is one line per card: what merged, what went wrong in words, when and how much, with a link to the History.
- The runner now keeps why it picked each job. **Differs from the mock-up:** the "When it was picked" plate shows once per card run instead of once per ticket, without Copilot's month (f298-08 fixes it).

### 2. How to test it yourself
1. On your phone, open the Overview and scroll to While you were away: one line per card. Tap "The whole night, step by step, in the History".
2. The History opens at its top, on the same stretch. Pick "today" or "the last 24 h" in the box to change it.
3. Press Play: a white ring goes from the oldest job to the newest, and the bar stays at the bottom of the screen. Try Pause, ◀, ▶ and 2×.
4. After f298-08 merges, look at a card with several tickets: each one opens with Claude's and Copilot's meters and "Why then".

### 3. Done when, as of now
- **Met:** `/history` shows the chosen stretch newest first, on a phone and a wide screen.
- **Met:** every job of the stretch is on it once, under its card, with its agent, role, outcome, time and cost.
- **Not yet:** each ticket's first job carries its meters and the runner's reason. The runner records the reason (checked on today's jobs), but the page shows a plate only on the first ticket of each card run. f298-08.
- **Met:** While you were away is one line per card.
- **Met:** `/timeline` is gone and sends to `/history`.

### 5. Decisions made along the way
- **The Play bar moves to the bottom of the screen once a step is on.** The page follows the ring and is very long on a phone, so Pause would scroll out of reach. The mock-up kept it at the top. *The review.*
- **The bar has a speed choice, and the stretch has its own box above it.** The mock-up had the stretch in the bar and no speed; the plan's text asked for a speed. *The lead, on f298-06.*
- **The runner's ticket check accepts a file that the ticket itself deletes.** Without it, f298-05 failed its own checks once the Timeline files were gone. *The lead, on f298-05.*

### 6. What next
- **Factory:**
  - A card's line reads oddly when one agent both failed and finished.
    > In While you were away, when the agent that failed a ticket also finished it, say "qwen needed 2 tries" instead of "qwen failed once, qwen finished it" (`_rough_text` in `factory_dashboard/queries.py`).
  - The away tests repeat themselves.
    > Simpler: in `tests/factory_dashboard/test_overview.py`, one helper that returns the away panel's card lines as text replaces the same lines copied into five tests, about 15 lines less.
  - Two ideas that build on the History.
    > On a card's page, show that card's own chapters from the History, so I can replay how one card was built without looking for its night.
    > On the History page, let me show only what went wrong (failed attempts, jobs that ran out of time and who took over), so I can read a bad night in a minute.

### 8. How the work went
- Both tickets the local model passed first time missed several of their own Done when lines with every check green. Its Play test pressed one button once and expected "Step 2", so the test agreed with the fault. The new tests play a whole night, across midnight, to its end.
  > Remember (engineering): A test of a control that runs by itself (a player, a timer, a poll) lets it run to its end and past midnight, because one press proves only that the button exists.
- The plate's test counted three plates and passed because its sample cards had few tickets. Reading the real page showed the gap at once: one plate on a card with nine tickets.

### 9. What clogged the factory line
- Six failed local attempts on three tickets (f298-02, f298-04, f298-07) took about 3 h; Sonnet then finished each in 5 to 9 minutes. The longest ran 75 minutes on f298-04, whose tests are in the very long `test_overview.py`.

<!-- runner report -->
<!-- /runner report -->
