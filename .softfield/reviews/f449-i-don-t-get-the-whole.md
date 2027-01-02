# Review: F449, A re-review shows its sections directly, without "The whole card, as it is now"

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
A re-review on a card's conversation no longer hides its sections behind "The whole card, as it is now": In short shows at once, and the rest is one tap away.
It matches its plan and its mock-up.

### 1. What changed
- "The whole card, as it is now" is gone. Under "Round 2: what changed since your comment" you now see In short, then the folds a first review has, each one tap away.
- On a re-review, two folds are now called "What changed, all rounds" and "How to test, all rounds", because the round's own text already says what changed last. A first review keeps the short names.
- "Not done yet", when there is one, comes right after In short on every review. On a re-review it used to come before the fold.
- The page's template is 10 lines shorter for it.

Matches the mock-up. The pictures also show the Code fold, which came with F464 after the mock-up was drawn.

### 2. How to test it yourself
1. On your phone, open the conversation of F314, Copilot's month meter shows its pace, and read down from Round 2. In short is there with nothing tapped, and the page reads well in that order.
2. Tap "Ideas from this review": its four ideas open with that one tap.
3. Open the conversation of F453, Fewer commits, which has had one review only: its folds are still called "What changed" and "How to test".

### 3. Done when, as of now
- **Met:** F314's conversation shows its In short under Round 2 with nothing tapped (the card's pictures, on a phone and a wide screen).
- **Met:** a re-review's ideas open with one tap, and no fold sits inside another (a browser test; F314's page lists its four ideas).
- **Met:** "The whole card, as it is now" is nowhere on the page (F314's page, F283's page and the tests).
- **Met:** a first review keeps its names and its order (F453's page, and the tests).
- **Your check:** a re-review reads well from top to bottom on your phone, with In short and the folds under the round's text.

### 6. What next
- **Factory:**
  - Seen in this card's pictures, and older than it:
    > On a card's conversation, the line "Nothing becomes a ticket until you approve it" is drawn over the bottom edge of the steps box, and it stays once everything is approved: give it some space, and hide it when nothing waits for my approval (`.card-head-note` in `factory_dashboard/static/dashboard.css`, `steps-note` in `factory_dashboard/templates/thread.html`).
  - Older complexity in the file this card touched:
    > Simpler: `factory_dashboard/templates/thread.html` draws "Needs your answer" in two ways, a plate on a re-review and an open fold on a first review; use the plate for both, about 5 lines less.

### 8. How the work went
- The local model did it at the first attempt, in 43 minutes. The ticket named the four tests that held the old fold, and the model rewrote those and no others.
- The ticket also asked that a re-review never scrolls sideways on a phone, but the test for that had none of the newly shown sections in it. This review added them, and the page passes.

<!-- runner report -->
<!-- /runner report -->
