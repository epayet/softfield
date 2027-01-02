# Milestone F449: A re-review shows its sections directly, without "The whole card, as it is now"

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f449-i-don-t-get-the-whole-start`. Report: [`.softfield/reviews/f449-i-don-t-get-the-whole.md`](../reviews/f449-i-don-t-get-the-whole.md).
> Planted by the owner on 2026-12-26.

## Notes
I don't get "the whole card as it is now" that I have to click on on rerevoews

## Expected outcome
A re-review on a card's thread has no fold around other folds. Under "Round N: what changed since your comment" come In short, then What changed, How to test, Ideas and Lessons and memory, each one tap away, as on a first review. Picture: `.softfield/cards/f449-mockup/re-review.html`.

**Done when:** F314's thread shows its In short under Round 2 with nothing tapped, its four ideas open with one tap, "The whole card, as it is now" is gone, and a first review looks as before.

**How to test it:** open `/planning/f314` on a phone: read down from Round 2, then tap Ideas from this review.

## Before and after
- `/planning/f314`

## Decisions
- **D1. The outer fold goes** (replaces the fold in F65's D3). With a round, the sections keep their order: the round, Needs your answer, In short, Not done yet, What changed, How to test, Ideas from this review, Lessons and memory, Sign off, The whole review. Not done yet is then drawn in one place, after In short, with or without a round.
- **D2. Two folds say they cover every round:** with a round, "What changed, all rounds" and "How to test, all rounds", because the round's own text above also says what changed and how to test it. Without a round, their names stay.
- **Builds on** the `details.part` folds of F261, A short review on the card's thread. **Removes** the outer `<details>`, its closing branch and the `not_done_yet` block in `factory_dashboard/templates/thread.html`. No new module, setting, request or style.

## What we found (2026-12-26)
- The fold is F65's (Review rounds until you sign off, D3): written when the rest of the review was long and open. F261's second round then made each section a closed fold of its own, so the outer one now only hides folds.
- It sits in `factory_dashboard/templates/thread.html`, section `#review`, under `{% if review.round_no %}`. It holds In short, What changed, How to test, Ideas and Lessons and memory. Needs your answer, Not done yet and Sign off were already outside.
- Five cards have had a re-review with a round so far: F261, F283, F311, F314 and F402, all signed off. All five have a What next section; F314's shows four ideas, two taps deep.
- No other text names the fold: not the review's prompt, nor `runner/instructions/lead.md`.
- Ready tickets that touch the same template (f439-01, f211-03, f211-05, f112-01, f268-03) change other parts of it: no ticket waits for another.

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | re-review-without-outer-fold | developer | 2 | | D1, D2 |
