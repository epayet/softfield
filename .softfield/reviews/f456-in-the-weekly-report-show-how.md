# Review: F456, The weekly report says who is steering: your ideas against the factory's

- **Status:** reviewed on 2026-12-28, round 1; one should-fix, fixed by the review. Ready for your sign-off.

## Sign-off sheet

### In short
The next weekly report will have one bullet on who is steering: your own ideas against the factory's suggestions, beside the week before's.
It matches the plan (text only, no mock-up). No report has been written with it yet.

### 1. What changed
- The lead who writes the weekly report now gets, for the whole factory and for each project, the week's new cards by who had the idea: you, reviews, weekly reports, the Projects page or the lead. It also gets how many suggestions you edited or turned down.
- Clean-up cards are named apart, so housekeeping doesn't pass for the factory's ideas.
- The bullets on last attempts and on lead tickets are now one each, to leave room for this one.
- A card you plant from a weekly report's idea says "The report of the week of 14 Dec suggested", not "Your note". No card comes from a report yet, so there was no page to picture.

### 2. How to test it yourself
1. After Claude's week resets today (28 December, 16:00 UTC), wait for the weekly report, then open the week of 21 December on the Reports page.
2. Under What changed, for the whole factory, find the bullet on who is steering. My own count from the database: 69 new cards, 24 yours and 45 suggested, 22 of those clean-ups. The week before: 36, 17 yours and 19 suggested, 5 of those clean-ups.
3. Read "edited" and "turned down" with care this time: 1 and 0. Both have only been recorded since about 26 December, so a rise from the week before means nothing yet.
4. Plant one of that report's ideas and open its card and its conversation: both name the report as the one who suggested it.

### 3. Done when, as of now
- **Met:** the report's brief gives, for the whole factory and each project, the new cards by who had the idea, the suggestions edited and the ones turned down, beside the week before's (tests).
- **Met:** clean-up cards are given apart, with the number of lines they hold (tests).
- **Met:** the brief asks for one bullet on who is steering under What changed, and one each on last attempts and lead tickets (tests).
- **Met:** a card planted from a weekly report's idea says the report suggested it, on its page and in its conversation (tests).
- **Met:** all the runner's and the dashboard's tests pass, with the lint and type checks.
- **Your check:** the bullet in the first real report tells you, in plain words, who is steering.
- **Your check:** the first card you plant from a report's idea names that report.

### 5. Decisions made along the way
- **"Edited" counts every suggestion you planted in other words that week, even a clean-up line added to an older card.** It says what you did with the suggestions, so it isn't a share of the new cards. *The lead, on f456-02.*
- **A "Simpler:" idea that got a card of its own, before clean-ups were gathered three to a card, counts as a clean-up card too.** That is why the week of 14 December has 5. *The lead, on f456-02.*

### 6. What next
- **Factory:**
  - A feature idea:
    > On a card a weekly report suggested, link its "The report of the week of 14 Dec" to that report on the Reports page, as a review's card links to its review (`card_suggestion` in `factory_dashboard/card.py`).

### 8. How the work went
- Two lead tickets, both by Sonnet at the first attempt, in 11 minutes for $1.39.
- The rule for "turned down this week" was written a second time for the count, beside the one that lists those ideas in the same report. The review made them one, so the list and the number can't disagree.

<!-- runner report -->
<!-- /runner report -->
