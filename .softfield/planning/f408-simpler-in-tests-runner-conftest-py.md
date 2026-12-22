# F408: Drop the unused slept list from the fake_clock test fixture

The planning thread behind F408's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-22 00:42

> Simpler: in `tests/runner/conftest.py`, `fake_clock` fills a `slept` list that nothing reads; drop it and its append (2 lines). From F399's review.

## The lead, 2026-12-22 00:46

> I checked the code, and the two lines are dead: `fake_clock` fills `slept` but only ever returns `clock`, and nothing reads the list. The plan is a single developer ticket that deletes them. It passes pre-flight.
>
> 1. **Confirmed in the code: the list is never read**: In tests/runner/conftest.py, fake_clock builds a slept list and appends to it on every fake sleep, but it only returns the clock. The slept lists in test_loop.py and test_session.py are those tests' own lists. They wrap or patch time.sleep themselves and don't use the fixture's list, so deleting the two lines changes no test.
>    Action: One ticket, f408-01-fake-clock-drops-slept.
> 2. **A developer builds it**: It only touches tests, follows the same kind of clean-up as F304, Simpler tests/runner/test_backup.py (done in one attempt), and is difficulty 1. That makes it developer work, not the lead's.
>    Action: Ticket goes to the developer.
>
> Proposals:
> - F408, Drop the unused slept list from fake_clock (plan)
