# Review: F299, A card says when the factory suggested it, and who

- **Status:** second sign-off round reviewed on 2026-12-26; two new findings, both fixed by the review; three older ones left as ideas; ready for your sign-off.

## Sign-off sheet

### In short
A card's page and its planning page say when the factory suggested it, who did, and whether you edited it; the board no longer does.
It matches its plan and mock-up; weekly reports' ideas and cards the runner plants itself still read as yours.

### This round
- **"I'm not interested in seeing that from the board":** the dashed tag is gone from every card on the board, in every stage. The key, "planted to build" and "growing" are as before.
  - To test: open the board and look at F356 or F368, which both had the tag.
- **"Still interesting to see when I click on it or even from its planning page":** both pages still say it, unchanged.
  - To test: open F296, then its planning thread; each has a closed line, "F286's review suggested".
- Ticket: f299-03-no-suggested-tag-on-the-board. The review then removed the code only the tag had used.

### 1. What changed
- On a card's page and its planning page, "Your note" becomes "F286's review suggested", with the day you planted it and a link to that review.
- It adds "edited by you" when you changed the words. Your own cards still say "Your note".
- New cards record who had the idea when you press Plant: you, a review, the lead or the Projects page. 75 of Softfield's cards are recorded as suggestions today.
- The board says nothing about it. Matches the mock-up.

### 2. How to test it yourself
1. Open the board on your phone: F356 and F368, in Planted, show no "review" tag beside their key.
2. Open F296 and, near the bottom, tap "F286's review suggested": the line under it links to F286's review. Its planning thread has the same line above the review.
3. On any review's What next, press Edit first on an idea, change a word and press Plant.
4. After the runner's next pick, open the new card: under "… review suggested" it says "edited by you".
5. Open F445 and see "The lead suggested"; open F293 and see "Your note".

### 3. Done when, as of now
- **Met:** a Plant box note is recorded as yours, as F453 is. Its header has no Area, unlike the plan's example: F133 removed areas since.
- **Met:** a review's idea is recorded with its review, as F454 is, and its note no longer ends with "From F…'s review."
- **Met:** a seed you approve says the lead suggested it: F445 to F448 are the first real ones.
- **Met:** a reworded idea says edited, and a Projects page plant names that page (by tests only: none has been planted for real since the change).
- **Met:** no card on the board says who suggested it, F296, F292 and F303 included.
- **Met:** F296's page and thread name F286's review and link to it, F303's add "edited by you", and F293's still say "Your note".
- **Met:** the thirteen cards the plan listed carry the fields.
- **Your check:** the first idea you reword and plant for real says "edited by you" on its page.

### 5. Decisions made along the way
- **The 53 cards planted between the plan and the build are recorded too.** Without it their pages would have called them yours. Whether you edited each one comes from comparing what you sent with the review's sentence. Their notes keep the old "From F…'s review." ending. *The review.*
- **Rewording a waiting plant on the Planning desk also counts as edited.** The plan only thought of the review's own edit box. *The review.*
- **Clean-up lines keep "From F…'s review." in their words.** One clean-up card gathers lines from up to three reviews, and its page names only the first. *The review.*
- **A review from another project is named without a link.** F336 came from travel-companion's M19, whose page isn't in Softfield. *The review.*

### 6. What next
- **Factory:**
  - Two kinds of plant the plan didn't know, and the other projects:
    > Show the cards planted from a weekly report's idea, and the ones the runner plants itself for missed set-up steps, as suggestions on their pages too: today `plant_origin` in `runner/planner.py` and `plant_missed_steps` in `runner/requests.py` record both as mine.
    > Record who suggested the other projects' cards that were planted from a review before 26 December, about 45 of them and most in travel-companion, from the plant requests the runner stored, as F299's review did for Softfield's.
  - Tickets that wait a long time:
    > When a lead ticket starts more than two weeks after it was written, tell its job the date and ask it to check the ticket's lists of files and the cards it names against today's before it changes anything, since F299, F301, F303 and F277 all ran on month-old plans.
  - Code this card touched:
    > Simpler: in `factory_dashboard/card.py`, `read_card_doc`, `_note` and `card_suggestion` each find and read the same card's doc; read it once and pass the text to all three, about 10 lines less.
  - A feature idea:
    > In the weekly report, show how many of the week's new cards were my own ideas and how many the factory suggested, and how many of those I edited or turned down, so I can see who is steering.

### 8. How the work went
- All three tickets passed at the first attempt. The first two followed a month-old plan, and that caused most of the first review's fixes.
- The board tag was built and removed the same day. The plan expected suggestions to be the exception, but 39 cards on the board had one by then.
- The last ticket asked for three unused fields to go; the local model left them, and neither the checks nor the checkpoint noticed. The review removed them.

<!-- runner report -->
<!-- /runner report -->
