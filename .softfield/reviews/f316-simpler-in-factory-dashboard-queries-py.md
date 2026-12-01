# Review: F316, away() reads its jobs once, one record per ticket

- **Status:** done, signed off by the owner on 2026-12-01.

**Status:** review done after round 1; ready for your sign-off.

### 1. What changed
- The Overview's "While you were away" panel shows the same things. Behind it, `away` in `factory_dashboard/queries.py` now goes through its jobs once instead of four times. It no longer runs a second query for each ticket's kind or rescans every job for each merged row.
- About 15 lines are gone from `away`. The review put back four comments the refactor had dropped, the ones that explain why the code does what it does.

### 2. How to test it yourself
1. Open the Overview on your phone and pick a span in "While you were away".
2. Check that the merged tickets, their labels ("1st try", "after 1 developer attempt", "lead ticket"), "finished" and "took" read as they did before.

### 3. Done when, as of now
- **Met:** every existing away test in `test_overview.py` and `test_queries.py` passes unchanged. The commit touched no test, and the review ran the whole suite (4,150 passed).
- **Met:** `away` runs one query on jobs, which now carries `t.kind`, and no separate query on tickets. Nothing inside the merged rows reads the jobs again.
- **Met:** `away` is shorter, by about 15 lines with the comments back (the card estimated 20).
- **Met:** all gates passed at the merge, on the first attempt.

### 6. What next
- **Factory:**
  > Simpler: in `factory_dashboard/queries.py`, `away()` counts the blocked tickets in one query and lists them in another; take the count as `len(blocked_ids)` and drop the counting query, about 5 lines.

### 8. How the work went
- The local model did this refactor on its first attempt in 14 minutes, with no Claude spend. The existing tests were enough to guard it.
- It also tidied away comments that weren't its to touch. A refactor ticket that says "stays as it is" should also say "keep its comments".

<!-- runner report -->
<!-- /runner report -->
