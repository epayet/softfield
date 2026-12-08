# Milestone F366: A ticket marked as a refactor skips the "tests fail on main" check

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-08.

## Notes
Let a ticket the planner marks as a refactor skip the "tests fail on main" check, because a move that keeps the page as it was can never fail on main, and M34's ticket was escalated only for that. From M34's review.

### From F369: The requirement for changes always need a test should be… (merged by the lead on 2026-12-08)
The requirement for changes always need a test should be relaxed a bit sometimes. In refractor only tickets, the tests should not change actually thus is a sign of trust that the code behaviour does not change. 
Also for static websites like video game guide, it may not need tests at all when it's simple and it doesn't have visual tests
