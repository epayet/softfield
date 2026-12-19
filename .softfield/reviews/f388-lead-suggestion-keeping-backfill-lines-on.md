# Review: F388, keeping a line on the Memory page can never make main fail its tests

- **Status:** done, signed off by the owner on 2026-12-19.

**Status:** round 1, no fix tickets; one finding fixed by the review.

### 1. What changed
- Keeping or dropping a Softfield line on the Memory page can no longer turn main red: no test reads the repo's `.softfield/project.md` any more, so the keep's no-test commit is safe again.
- The lead's and the planner's briefs now say `engineering` means taste true in any project, and that a rule naming Softfield's files, pages or tools goes under Softfield. The words are written once, so a memory suggestion lands in the right file.
- The review removed a helper the backfill tests no longer needed (`_kept`, about 10 lines).

### 2. How to test it yourself
1. On the Memory page, keep one Softfield backfill line that's still waiting, then drop another.
2. On the desk, check that no "main fails tests" item appears after the next Softfield ticket runs.
3. On a planning thread, say "from now on, never …" about a Softfield page: the lead's suggestion should say `Remember (softfield)`, not `Remember (engineering)`.

### 3. Done when, as of now
- **Met:** D1: no test in the memory tests reads the repo's `project.md`; the two backfill tests check only the package's default owner and engineering files, and the backfill still has lines of all three scopes.
- **Met:** D2: no new test run on a keep and no main watcher were added.
- **Met:** D3: one string holds the three scopes' meanings for the review and planner briefs; `lead.md` item 8 says the same of `engineering`, and a test keeps them equal.
- **Your check:** a planner's next memory suggestion about a Softfield-only rule goes under Softfield (step 3).

### 5. Decisions made along the way
- **The `_kept` skip went.** The tests now read only the package defaults, which never hold a kept line, so the skip never fired and could only hide a stale backfill line. The developer had left it although the ticket said it should go if unused. *The review.*

### 6. What next
- **Factory:**
  > On the Memory page, flag an engineering line that names a file path, a dashboard page or a Softfield command, and offer to keep it under the project instead.

### 8. How the work went
- The ticket's "remove it if nothing needs it" was skipped by the developer and the checkpoint after it didn't catch it. A conditional removal needs a test or a fact the developer must check, or it gets left in. The review checked it by grepping the default files for the backfill lines.
- The wrong scope on F388's thread came from a brief that shortened the ADR's definition. Writing the words once, with a test pinning `lead.md` to them, removes the drift for good.

<!-- runner report -->
<!-- /runner report -->
