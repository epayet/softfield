# Review: F428, Clean-ups: archived threads, the Milestones list and a repeated logo test

- **Status:** reviewed on 2026-12-27, waits for the owner's sign-off.

## Sign-off sheet

### In short
The three clean-ups are in: Planning builds its archived threads once, the Milestones list reads its milestones once, and the repeated logo test is gone.
It matches the plan (no mock-up), and no page is meant to look different.

### 1. What changed
- Nothing you should notice: Planning's Set aside and Archived lists and the Milestones list keep their rows, words and order.
- Behind Planning, one function makes both lists in one pass, where the whole list used to be built twice on every load.
- About 50 lines of the dashboard's code are gone: 10 by the tickets, 40 by this review. The repeated logo test (29 lines) went too.

### 2. How to test it yourself
1. Open Planning and unfold Set aside, then Archived, near the bottom. On 27 December they held 14 and 400 threads, the most recently archived first, and no thread should be in both.
2. Open the Milestones list from the board. What is in progress comes first, then what hasn't started in the queue's order, then what is done, the latest first.

### 3. Done when, as of now
- **Met:** one function gives both the archived and the set-aside threads, from one pass (`archived_lists` in `factory_dashboard/planning.py`).
- **Met:** the Milestones list's own function reads the milestones table once (`milestone_rows` in `factory_dashboard/milestones.py`).
- **Met:** the repeated logo test is gone. It had moved to `tests/factory_dashboard/test_base.py` since the plan named `test_app.py`.
- **Met:** all 6,616 runner and dashboard tests pass, with the lint and type checks.

### 5. Decisions made along the way
- **The three tests added by the two fix tickets are removed.** They checked a trend whose title differs from its milestone's, which can't happen: both come from the same row. The page's tests already check the titles. *The review.*
- **No test counts how often the milestones table is read.** A checkpoint asked for one; it would hold the code's shape in place, not anything the page shows. *The review.*

### 6. What next
- **Factory:**
  - A checkpoint's wrong finding cost two tickets here (see "How the work went"):
    > When Copilot does a checkpoint in the lead's place and says a merge changed what a page shows, make it quote the line the merge changed and what that line was before, because each of its findings becomes a ticket with nobody checking it (`CHECKPOINT_STAND_IN` in `runner/prompts.py`).
  - Older code in the files it touched:
    > Simpler: in `tests/factory_dashboard/test_milestones.py`, about eight tests cut the table into rows and cells by hand where `_row_cells` already does it; use it, or one small helper for the order of the keys, everywhere, about 40 lines less.
    > Simpler: `milestone_rows` in `factory_dashboard/milestones.py` sorts the keys into three lists, then goes through every row once per list to group them again; give each row its group in one sort key, about 15 lines less.

### 8. How the work went
- All five developer tickets passed at the first attempt, on the local model.
- Copilot's checkpoint said the list had stopped using the milestone's own title. It hadn't: that line was untouched, and the title comes from the same table. It was right that the rows were still being copied, but the fix only changed the kind of copy, so this review removed it.

### 9. What clogged the factory line
- About 40 minutes of the local model went on the two fix tickets, and nearly all they added is removed. The checkpoint idea under "What next" is the fix.

<!-- runner report -->
<!-- /runner report -->
