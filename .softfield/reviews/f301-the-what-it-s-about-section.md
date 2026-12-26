# Review: F301, A reviewed card's page opens on What changed

- **Status:** review round 1 done on 2026-12-26; one finding, fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
A reviewed card's page now opens on What changed, and what the card was meant to do is a closed fold further down.
It matches the plan and the mock-up.

### 1. What changed
- On a reviewed card, "What it's about" is gone from the top. What changed comes straight under the head, or after "Needs your answer" when something waits for you.
- "What it was meant to do" is the first fold of Behind it, with the count beside it, such as "Done when: 4 met · 2 your check".
- A Done when line that is still "Not yet" shows at the top of What changed, with a yellow edge, so it is never folded away.
- A card not reviewed yet looks as before, and your rule in `project.md` now says the same. Matches the mock-up, except that Not yet lines come as bullets. The pictures show no Not yet line, because neither card has one; F311's live page does.

### 2. How to test it yourself
1. On your phone, open F286's page from the Board: What changed starts on the first screen.
2. Scroll to Behind it and open "What it was meant to do": the plan's outcome, then Done when as of now.
3. Open F311's page: "Not yet · from Done when" heads What changed.
4. Open a card still being built: it starts with "What it's about", your note included.

### 3. Done when, as of now
- **Met:** F286's page shows What changed's first lines on a phone's first screen (the after picture).
- **Met:** the first fold reads "What it was meant to do · Done when: 4 met · 2 your check" (F286's live page).
- **Met:** a Not yet line shows at the top of What changed (F62, F309 and F311, live pages).
- **Met:** a card with no review looks as before (this card's own live page, before this review).

### 5. Decisions made along the way
- **An old card with no outcome and no Done when gets no "What it was meant to do" fold.** On F266 it opened on nothing. *The review.*
- **Not yet lines are plain words in bullets.** There can be several, and a link in one isn't tappable there; the full line is in the fold. *The developer, on f301-01.*
- **The count is worked out in `sheet.py`, not `milestones.py` as the plan said.** The thread's count already lived there, so both pages use the same one. *The ticket, f301-01.*

### 6. What next
- **Factory:**
  - Fixes seen while reading the live pages and running the tests:
    > About 235 reviewed cards show the lines "<!-- runner report -->" and "<!-- /runner report -->" as text at the end of Lessons or What clogged the line: end a sheet's last section at that marker in `signoff_sections` (`runner/milestone.py`), and clean the sheets already stored.
    > Give the review's instructions the test command with the project's own number of workers (`test_workers`, in `runner/prompts.py`): Softfield's full suite didn't finish in 10 minutes in one process, and took under 2 minutes on 16.
    > Two waiting tickets, f215-02 and f37-01, still change `runner/instructions/author/owner.md`, but the rules they mean are in `.softfield/project.md` since F180: replan both before they run and block as f301-02 did.
    > Simpler: in factory_dashboard/templates/milestone.html, the "How it grew" list and the three savings figures are each written twice, once for a card with a review and once without; make each one macro, about 10 lines less.
  - A feature idea:
    > On a reviewed card, let me plant a "Not yet" line from the top of What changed with one press, so what the card didn't finish becomes its own card.

### 8. How the work went
- f301-01 was too much for the local model: one attempt timed out and one never edited a file. Sonnet then built it in 8 minutes for $0.51.
- f301-02 was planned a month before it ran. The rule had moved to another file by then, so the job found nothing to change and stopped. Your planner repointed it and it went through.

### 9. What clogged the factory line
- 95 minutes on the local model's two failed attempts at f301-01. The 20-minute no-edit stop cut the second one short.
- 31 hours between f301-02's blocked job and its merge. Fix: the two other tickets with the same old file are the third line under Factory.

<!-- runner report -->
<!-- /runner report -->
