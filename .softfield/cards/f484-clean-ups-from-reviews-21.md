# Milestone F484: Clean-ups from reviews: text escaping, the ticket guide, runner-listed proposals

> **State:** idea · **Origin:** review · **From:** F37 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Notes
- Simpler: `_escape` in `factory_dashboard/merges.py` escapes text by hand, which Python's own `html.escape` does; use that, about 5 lines less. From F37's review.
- Simpler: `runner/instructions/task-writing.md` still opens with "Evidence so far: 5 tasks" and ends with an open question about M2's four tasks, both long overtaken by the numbers under ADR 73; drop both, about 6 lines less in what the lead reads. From F163's review.
- Simpler: `with_mockups` in `runner/planner.py` and `_with_adr_00` in `runner/planner_job.py` each write out the same "Listed by the runner" proposal; make it one small function both call, about 8 lines less. From F165's review.
