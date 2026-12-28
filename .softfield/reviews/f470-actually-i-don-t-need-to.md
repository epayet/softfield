# Review: F470, No notification when a plan I planted to build is approved, only when it's held

- **Status:** done, signed off by the owner on 2026-12-28.

## Sign-off sheet

### In short
A plan you planted to build is now approved without a notification; your phone hears of it only when it is held for you.
It matches the plan (no mock-up: no page changed).

### 1. What changed
- "A plan you planted to build was approved" no longer comes, in the fast lane or not. The card's thread and the board still say it.
- When the approval doesn't go through (a ticket fails its checks, a clash with main), your phone now says "The lead answered you" and opens the card's thread. Before, only the desk said so.
- "The plan you approved with a note is queued" still comes.

### 2. How to test it yourself
1. Plant a small idea with "Plant and build", and wait for the lead's reply and the runner's next pick.
2. Check that no notification came, that the card's thread says "Approved on its own: you planted it to build", and that its tickets are on the board.

### 3. Done when, as of now
- **Met:** the one ticket, f470-01, is merged.
- **Met:** a plan planted to build whose approval doesn't go through puts why on your desk and sends one notification (tests; none of the 65 such approvals so far was refused, so there is no real case to look at).
- **Your check:** planting a small idea with "Plant and build" brings no notification, while its thread says it was approved on its own and its tickets are on the board.

### 5. Decisions made along the way
- **An approval that git itself fails on is held for you too.** The plan covered refusals only; such a failure reached neither your desk nor your phone, and silence now means "approved". *The review.*

### 8. How the work went
- One lead ticket, by Sonnet at the first attempt, in 4 minutes for $0.61.
- Taking a notification away gave its silence a meaning. The plan saw that for refusals and closed the gap; the review found the one case left, a failure of git.

<!-- runner report -->
<!-- /runner report -->
