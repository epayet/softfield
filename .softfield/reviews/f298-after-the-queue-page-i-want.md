# F298 review: History: what ran, card by card, with the meter and the reason at each pick

- **Status:** done, signed off by the owner on 2026-12-24.

**Status:** round 2 done, ready for your sign-off. Score 5/10. Every blocking and should-fix finding is fixed; one wording nit is left as a suggestion.

### 1. What changed
- A new page, History, tells the night card by card, newest first: every job in order, who ran it, why that agent, what came of it, how long and how much. It takes the Timeline's place in the menu, and old Timeline links land on it.
- Play steps through the jobs oldest first, opens the card each is in and rings it. Before this review it played a night in the wrong order after midnight, and the page opened scrolled halfway down.
- While you were away is one line per card: what merged, what went wrong in words, when and how much, with a link to the History.
- Each ticket opens with "When it was picked": Claude's 5-hour and week meters, Copilot's month, and "Why then", which the runner now keeps. Jobs from before 22 Dec 14:30 say "not recorded then".

Differs from the mock-up in the Play bar only (see 5); the rest matches it. The stored after pictures predate this round's last fix to the plates.

### 2. How to test it yourself
1. On your phone, open the Overview and scroll to While you were away: one line per card. Tap "The whole night, step by step, in the History".
2. The History opens at its top, on the same stretch. Pick "today" or "the last 24 h" in the box to change it.
3. Press Play: a white ring goes from the oldest job to the newest, and the bar stays at the bottom of the screen. Try Pause, ◀, ▶ and 2×.
4. Look at F298 itself, near the top: each of its tickets opens with the three meters and "Why then", for example "place 2, developer ticket".

### 3. Done when, as of now
- **Met:** `/history` shows the chosen stretch newest first, on a phone and a wide screen.
- **Met:** every job of the stretch is on it once, under its card, with its agent, role, outcome, time and cost.
- **Met:** each ticket's first job carries its meters and the runner's reason. Checked on last night's real jobs: every ticket has one plate. No job has yet passed over a waiting line, so "Passed over: …" is checked by tests only.
- **Met:** While you were away is one line per card.
- **Met:** `/timeline` is gone and sends to `/history`.

### 5. Decisions made along the way
- **The Play bar moves to the bottom of the screen once a step is on.** The page follows the ring and is very long on a phone, so Pause would scroll out of reach. The mock-up kept it at the top. *The review.*
- **The bar has a speed choice, and the stretch has its own box above it.** The mock-up had the stretch in the bar and no speed; the plan's text asked for a speed. *The lead, on f298-06.*
- **A meter that had reset by the time a job started is left out of its plate.** The last reading was of the window before, so it would show 100% on a fresh one. *The review, on f298-08.*
- **A card's own jobs (review, checkpoint, planner reply) get a plate too.** The plan spoke of tickets only, but these are picked in the same way. *The review, on f298-08.*
- **The runner's ticket check accepts a file that the ticket itself deletes.** Without it, f298-05 failed its own checks once the Timeline files were gone. *The lead, on f298-05.*

### 6. What next
- **Factory:**
  - A card's line reads oddly when one agent both failed and finished.
    > In While you were away, when the agent that failed a ticket also finished it, say "qwen needed 2 tries" instead of "qwen failed once, qwen finished it" (`_rough_text` in `factory_dashboard/queries.py`).
  - Three of the four tickets the local model passed first time here left Done when lines undone, with every check green.
    > Before a developer's ticket merges, have a cheap agent read its diff against each Done when line and send it back when a line isn't built, because f298-03, f298-06 and f298-08 all merged with lines missing.
  - The away tests repeat themselves.
    > Simpler: in `tests/factory_dashboard/test_overview.py`, one helper that returns the away panel's card lines as text replaces the same lines copied into five tests, about 15 lines less.
  - Two ideas that build on the History.
    > On a card's page, show that card's own chapters from the History, so I can replay how one card was built without looking for its night.
    > On the History page, let me show only what went wrong (failed attempts, jobs that ran out of time and who took over), so I can read a bad night in a minute.

### 8. How the work went
- The first two tickets the local model passed first time missed several of their own Done when lines with every check green. Its Play test pressed one button once and expected "Step 2", so the test agreed with the fault. The new tests play a whole night, across midnight, to its end.
  > Remember (engineering): A test of a control that runs by itself (a player, a timer, a poll) lets it run to its end and past midnight, because one press proves only that the button exists.
- The plate's test counted three plates and passed because its sample cards had few tickets. Reading the real page showed the gap at once: one plate on a card with nine tickets.
- The fix ticket for that plate named the exact line at fault, and still merged with it unchanged and the test still counting three. The review then fixed it and wrote tests that compare each ticket's whole plate; the first suggestion under 6 would catch this earlier.

### 9. What clogged the factory line
- Six failed local attempts on three tickets (f298-02, f298-04, f298-07) took about 3 h; Sonnet then finished each in 5 to 9 minutes. The longest ran 75 minutes on f298-04, whose tests are in the very long `test_overview.py`.
- f298-08 ran 41 minutes and left its main line undone, which cost this second review the fix.

<!-- runner report -->
<!-- /runner report -->
