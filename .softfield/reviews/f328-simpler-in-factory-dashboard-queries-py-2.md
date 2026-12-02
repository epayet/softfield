# Review: F328, the blocked count comes from the blocked list

- **Status:** done, signed off by the owner on 2026-12-02.

**Status:** round 1: no findings. The loop stops: ready for your sign-off.

### 1. What changed
- Nothing you will see: the "while you were away" summary shows the same blocked count and the same blocked-ticket links as before.
- Under the hood, `away()` in `factory_dashboard/queries.py` now asks the database for the blocked tickets once and counts the list, instead of a second counting query (6 lines gone).

### 2. How to test it yourself
1. Open the dashboard's overview on your phone while a ticket is blocked.
2. Check that the away summary's blocked count matches the number of blocked-ticket links next to it.

### 3. Done when, as of now
- **Met:** `away()` runs one query on blocked tickets, and `Away.blocked` is the length of `blocked_ids`.
- **Met:** no test file changed; the 19 away tests in `tests/factory_dashboard/test_overview.py` pass as they were.

### 8. How the work went
- A difficulty-1 ticket that follows the card word for word suits the local model: it went through in one attempt and about 8 minutes, with nothing for the lead to redo.

<!-- runner report -->
<!-- /runner report -->
