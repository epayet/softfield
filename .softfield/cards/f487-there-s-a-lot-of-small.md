# Milestone F487: Clean-up cards gather five lines instead of three

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f487-there-s-a-lot-of-small-start`. Report: [`.softfield/reviews/f487-there-s-a-lot-of-small.md`](../reviews/f487-there-s-a-lot-of-small.md).
> Planted by the owner on 2027-01-02.

## Notes
There's a lot of small cleanups maybe we bump the cleanup clustering to 5 instead of 3?

## Expected outcome
A "Clean-ups from reviews" card gathers five lines before it goes to the lead, so the same clean-ups need fewer plans, reviews and sign-offs. Cards already sent or planned stay as they are.

## Done when
- a clean-up card is sent to be planned and built by its fifth line, not its third, and the sixth line starts a new card
- the open clean-up card (F488 on 2027-01-02) goes on gathering up to five
- all gates pass

## What I found (2027-01-02)
- **The number is one constant,** `GATHER = 3` in `runner/planner.py` (F398 D4). `_gather` in `runner/planting.py` reads it twice: for room on a card, and for the line that fills it. "three" is also written in `GATHERED_WORDS` (the message the full card sends) and in two comments in `runner/planner.py`. No page, prompt or doc outside F398's own card says the number.
- **How many:** 23 clean-up cards on Softfield since 2026-12-22, holding 67 lines. At five a card, the same lines fill 14. 71 lines were planted on all projects from 22 Dec to 2 Jan, about six a day (metrics `owner_requests`).
- **What a card costs on top of the work:** the 21 planned ones cost $31.36 to plan, $1.49 each (metrics `jobs`). Two were reviewed: F419 $1.13, F428 $1.54. Each also needs one sign-off.
- **The pile:** 2 of the 21 planned cards are done; 19 are ready, with 42 of the 129 ready tickets. The number per card doesn't change how many tickets there are: a card has one ticket per line.
- **Clean-ups bring clean-ups:** the reviews of F419 and F428 cleared six lines and wrote three new ones (on F463, F466 and F467). A review may write two at most, whatever the card's size (ADR 52).
- **F486** holds three lines and has its thread already, so it gathers no more and is planned with three. **F488** holds one and has no thread: it fills to five. Nothing to migrate.
- **Sizes:** `runner/planner.py` has about 1,580 lines of 2,000, and the change adds none.

Ruled out:
- **A setting per project:** nobody has asked for two different numbers, and a card with too few lines can be sent from its thread at any time.
- **Regrouping the 19 ready cards:** they are planned and paid for, and the runner doesn't merge cards that have tickets.

## Decisions
- **D1.** `GATHER` becomes 5. It replaces F398 D4's three.
- **D2.** The number is written once: `GATHERED_WORDS` takes it from `GATHER`, and the comments no longer name it.
- **Builds on** F398's gathering. It adds no mechanism, so nothing becomes removable.

## Before and after
- `/milestones/f481-signing-a-card-off-also-closes`

The first idea under What next is a `Simpler:` line: the sentence under its buttons says how many lines fill a clean-up card.

## Tickets
- f487-01-clean-up-cards-gather-five (lead, difficulty 1): D1, D2. The lead's because `runner/` is protected.
