# Milestone F466: Clean-ups from reviews: a merge's last steps, one merge search, table tests

> **State:** ready · **Origin:** review · **From:** F453 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
- Simpler: `_merge` in `runner/developer_job.py`, and `_settle_lead_task` and `_finish_branch` in `runner/lead_job.py`, each record the ticket, rate it and delete its branch after `merge_ticket`; let `merge_ticket` do all three, about 6 lines less. From F453's review.
- Simpler: `_plan_commit` in `runner/milestone.py`, and `_ticket_files` and `_merged_since` in `runner/review_job.py`, each build the same search for the merges of a list of tickets; make it one function, about 4 lines less. From F453's review.
- Simpler: in `tests/factory_dashboard/test_milestones.py`, about eight tests cut the table into rows and cells by hand where `_row_cells` already does it; use it, or one small helper for the order of the keys, everywhere, about 40 lines less. From F428's review.

## Expected outcome
The same behaviour from less code: a merged ticket is recorded, rated and its branch deleted in one place, whoever did the work; the merges of a card's tickets are found by one search; and the Milestones page's tests read its table one way. Nothing changes on a page.

## Done when
- `merge_ticket` records the ticket, rates it and deletes its branch, and the three places that merge a branch no longer do (f466-01)
- one function finds the merges of a list of tickets, and the three places that built the search call it (f466-02)
- `tests/factory_dashboard/test_milestones.py` cuts the table into rows and cells in one place, and every test is still there (f466-03)
- all gates pass

## What I found (2026-12-27)
- **The three merges are the same after `merge_ticket`:** `_merge` in `runner/developer_job.py`, `_settle_lead_task` and `_finish_branch` in `runner/lead_job.py` each call `record_ticket` with who merged it and the commit, then `rate_finished`, then `git branch -D`. `_finish_branch` adds the escalation's note to the report in between, which neither step reads.
- **A fourth merge stays as it is:** an escalation answered "implemented" (`_settle_escalation`) commits on main itself, with no branch to squash, so it never calls `merge_ticket`.
- **One test patches the old place:** `test_a_skip_is_too_late_once_an_escalations_work_goes_to_main` in `tests/runner/test_lead_job.py` replaces `rate_finished` in `runner/lead_job.py`. Its "finish" case will need the one in `runner/ticket_checks.py`; its "implemented" case keeps the old one.
- **No import cycle:** `runner/ticket_checks.py` imports `record_ticket` and `rate_finished` already, for `block`.
- **The three searches differ only in what they print:** the commits' ids (`_plan_commit`, `_ticket_files`) or their dates (`_merged_since`). Two other searches of the `Task:` line do something else and stay: one ticket's latest merge on main (`runner/bench.py`), and every merge beside reviews and approvals (`runner/due_reviews.py`).
- **The tests of the Milestones page:** ten tests cut the table by hand. `_row_cells` reads the `<td>` cells of the row whose key is exactly the one asked, so it fits all but the order of the keys. Two of the ten look for "F1" anywhere in the key, which also takes F10's row.
- **Near it in the queue, any order works:** f457-01, bug-63 and f260-01 change the lead's job or the milestone module; f413-03, f432-01 and f456-02 change the review job; f440-08, f296-06, f296-07 and f368-06 change or run the Milestones tests.

## Decisions
- **D1.** `merge_ticket(s, branch, message, ticket, footer, by)` in `runner/ticket_checks.py` squashes, records the ticket as merged by `by`, rates it, deletes `branch` and returns the commit alone: no caller needs the ticket's new path any more.
- **D2.** `Git.merges_of(tickets, show="%H")` in `runner/gitops.py` returns what `show` prints of each merge of `tickets`, newest first, and nothing for no tickets. `_plan_commit`, `_ticket_files` and `_merged_since` call it.
- **D3.** In the Milestones tests one helper cuts the table; `_row_cells` and a new `_keys(html)`, the keys in the page's order, read from it.
- **D4.** The first two tickets are the lead's, as `runner/` is protected; the third is a developer's.
- **Builds on** `merge_ticket`, `Git` and `_row_cells`; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f466-01-a-merge-finishes-its-ticket (lead, refactor): D1
- f466-02-one-search-for-merges (lead, refactor): D2
- f466-03-milestones-table-read-one-way (developer, tests only): D3
