# Milestone F388: Keeping a line on the Memory page can never make main fail its tests

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-19. Base: git tag `f388-lead-suggestion-keeping-backfill-lines-on-start`. Report: [`.softfield/reviews/f388-lead-suggestion-keeping-backfill-lines-on.md`](../reviews/f388-lead-suggestion-keeping-backfill-lines-on.md).
> Planted by the owner on 2026-12-10.

## Notes
lead suggestion:  Keeping backfill lines on the Memory page made main red for two hours (2026-12-10, 10:18), because two tests in tests/runner/test_memory.py read the live instruction files, and nothing on the desk said main was red. A memory commit should run the tests it can break before it lands, and a red main should show on Needs you at once. -- i'm not sure it should run tests every memory change, that sounds slow but it shouldn't break main for sure

## Plan (2026-12-14)
Fix the cause, not the path: a memory keep commits `.softfield/project.md` without tests because `HOOK_SKIPS` (`runner/checks.py`) says that file can't break a check. That promise was false only because two tests read the live file. Make it true again; add no test run to the keep and no main watcher. One developer ticket, nothing on screen, so no mock-up.

## Decisions
- **D1, no test reads a file the owner writes from the dashboard:** the backfill tests in `tests/runner/test_memory.py` stop reading the repo's `.softfield/project.md`; they keep checking the package defaults (`owner.md`, `engineering.md`), which a keep never writes. Builds on: nothing new. Removable: the `_kept` skipping commit 252da42a added, if nothing needs it after the change.
- **D2, no new red-main check:** nothing between 10:18 and 12:32 ran a Softfield ticket (only video-game-guide's m11 jobs and planners), so no gate saw main. A ticket on Softfield would have raised the "main fails tests" desk item at once (`_main_is_red`, `runner/developer_job.py`). A watcher that runs the suite on each new main head costs a full test run per change, the cost the owner didn't want.

- **D3, the scope words say what ADR 59 meant** (owner, 2026-12-15, after the planner put a Softfield rule under `engineering`): the review and planner briefs shortened `engineering` to "how code should be built", dropping ADR 59 item 1's "true of any code". One string in `runner/prompts.py` holds the three scopes' meanings for both briefs; `lead.md` item 8 says the same, a test keeps them equal. Builds on ADR 59 item 1; removes the two copies of the words in the briefs.

## Tickets
- `f388-01-backfill-tests-leave-project-md`: D1.
- `f388-02-engineering-scope-means-any-project`: D3 (lead, protected).
