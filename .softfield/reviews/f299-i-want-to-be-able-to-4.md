# Review: F299, A card says when the factory suggested it, and who

- **Status:** review round 1 done on 2026-12-26; seven findings, four fixed by the review and three left as ideas; ready for your sign-off.

## Sign-off sheet

### In short
A card that began as a factory suggestion now says so, with who suggested it and whether you edited it; no tag means it's yours.
It matches its plan and mock-up; weekly reports' ideas and cards the runner plants itself aren't tagged yet.

### 1. What changed
- On the board, a suggested card has a small dashed tag beside its key: "F286 review", or "F290 review · edited" when you changed the words.
- On the card's page and its thread, "Your note" becomes "F286's review suggested", with the day you planted it and a link to that review.
- 66 of Softfield's cards carry the tag: the 13 the plan listed, and 53 planted from reviews since then.
- New cards record it when you press Plant: you, a review, the lead or the Projects page. Matches the mock-up.

### 2. How to test it yourself
1. Open the board on your phone: F296 says "F286 review", F303 says "F290 review · edited", and F314 has no tag.
2. Open F296 and tap "F286's review suggested": the line under it links to F286's review.
3. On any review's What next, press Edit first on an idea, change a word and press Plant.
4. After the runner's next pick, find the new card on the board: its tag ends with "· edited".
5. Write a note in the Plant box and plant it: that card has no tag.

### 3. Done when, as of now
- **Met:** a Plant box note is recorded as yours. Its header has no Area, as the plan's example showed: F133 removed areas since.
- **Met:** a review's idea is recorded with its review, and its note no longer ends with "From F286's review."
- **Met:** a reworded idea says edited, a seed you approve says the lead, and a Projects page plant says so (tests: none has been planted for real since the change).
- **Met:** the board's tags on F296, F292 and F303.
- **Met:** F296's page and thread name F286's review and link to it, F303's adds "edited by you", and F293's still says "Your note".
- **Met:** the thirteen cards carry the fields.
- **Your check:** steps 3 and 4 above, the first real plant with your own words.

### 5. Decisions made along the way
- **The 53 cards planted since the plan are tagged too.** Without it the board would have shown them as yours. Whether you edited each one comes from comparing what you sent with the review's sentence. Their notes keep the old "From F…'s review." ending. *The review.*
- **Rewording a waiting plant on the Planning desk also counts as edited.** The plan only thought of the review's own edit box. *The review.*
- **Clean-up lines keep "From F…'s review." in their words.** One clean-up card gathers lines from up to three reviews, and its tag names only the first. *The review.*
- **A review from another project is named without a link.** F336 came from travel-companion's M19, whose page isn't in Softfield. *The review.*

### 6. What next
- **Factory:**
  - Two kinds of plant the plan didn't know, and the other projects:
    > Tag the cards planted from a weekly report's idea, and the ones the runner plants itself for missed set-up steps, as suggestions too: today `plant_origin` in `runner/planner.py` and `plant_missed_steps` in `runner/requests.py` record both as mine.
    > Tag the other projects' cards that were planted from a review before 26 December, about 45 of them and most in travel-companion, from the plant requests the runner stored, as F299's review did for Softfield's.
  - Tickets that wait a long time:
    > When a lead ticket starts more than two weeks after it was written, tell its job the date and ask it to check the ticket's lists of files and the cards it names against today's before it changes anything, since F299, F301, F303 and F277 all ran on month-old plans.
  - Code this card touched:
    > Simpler: in `factory_dashboard/card.py`, `read_card_doc`, `_note` and `card_suggestion` each find and read the same card's doc; read it once and pass the text to all three, about 10 lines less.
  - A feature idea:
    > In the weekly report, show how many of the week's new cards were my own ideas and how many the factory suggested, and how many of those I edited or turned down, so I can see who is steering.

### 8. How the work went
- Both tickets passed at the first attempt, in about 8 minutes each, and did what they said. The faults came from the plan's age: it was written on 25 November and ran a month later.
- The plan left "edited" to F302, which was finished on 1 December without it, and neither ticket checked. The factory's notes on planning now say to check whether a card you rely on is already done.

<!-- runner report -->
<!-- /runner report -->
