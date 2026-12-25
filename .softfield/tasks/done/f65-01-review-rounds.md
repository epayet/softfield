---
id: f65-01-review-rounds
milestone: f65-what-happens-if-i-comment-on
agent: lead
difficulty: 6
depends_on: []
files:
  - runner/milestone.py
  - runner/loop.py
tests:
  - tests/runner/test_milestone.py
  - tests/runner/test_loop.py
---

### Goal
A reviewed card whose owner approved more work gets a new review once that work is built, reading everything of the card's merged since its last review.

### Context
Read `.softfield/cards/f65-what-happens-if-i-comment-on.md` (D1, D2), then `_reviewed`, `due_reviews`, `run_due_review`, `_last_round`, `_round_subject`, `_first_scope` and `review_milestone` in `runner/milestone.py`, and `_queue_due_review` in `runner/loop.py`.
- **The rule, read from git (D1).** A new round is due for a card not signed off, whose review has stopped (`_reviewed`), when main has, after the card's last review round commit (`review F59 round 2`, or the older `review <key> round 2 (by Claude)`), a commit whose subject starts `F59 plan approved` and, after that one, a merge of one of the card's tickets (its `Task:` trailer). Nothing is written at the approval. `due_reviews` adds these cards under its existing condition that none of the card's tickets is building.
- Check `signed_off` and the ticket folders before reading any log: `due_reviews` runs at every pick, over hundreds of done cards.
- **The start (D2).** `run_due_review`, on such a card, tags `<key>-round-<n>-start` on that last review commit (n = 2 for the first), sets `state.review_counts[key]` to `[]` and drops `state.review_stop[key]`, as `_review_again` in `runner/requests.py` does, and saves the state. An empty list, not a dropped key: with no key, `_reviewed` takes the report file for a finished review. The base is the card's latest round tag when it has one, else `<key>-start` as today, so a round parked or restarted goes on from the same base.
- A review with no round commit (written outside the runner, or stopped before its first round) has no new round.
- `_queue_due_review` marks one card `metrics.REVIEW_DUE` today, the one it queues. Mark every card with a new round due, so that the dashboard keeps them all off To sign off (f65-05).

### Done when
- with a review round commit, then a plan approval, then a merged ticket of the card, `due_reviews` lists the card, and `run_due_review` reviews from a tag on the review round's commit
- two approvals before the new review give one round, whose base is still the last review's commit, so the first approval's tickets are read too
- while one of the card's tickets is in ready, blocked or escalated, it isn't due
- an approval whose tickets were all set aside, or that queued none, makes no round
- a review's own last fixes, merged with no approval since, make no round
- another card's approval or merge makes no round (F5 against F59)
- a round that was parked or restarted goes on with the same base and tag; after it stops, the card isn't due again until another approval and merge
- a signed-off card is never due
- two cards with a round due are both marked "review due" at the same pick
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
