# Review: F315, Copilot's pre-review never starts under softfield run

- **Status:** done, signed off by the owner on 2026-12-01.

**Status:** round 1 done, no open findings (two nits, said here); ready for sign-off.

### 1. What changed
- When Claude is out and no project has anything it can start, `softfield run` now starts Copilot's pre-review of the milestone the queue page's "Next:" names, in your project order. Before, it never could: no pre-review job had ever run.
- A project you paused, archived or that is still being set up gets no pre-review, and while the whole factory is paused none starts.

### 2. How to test it yourself
1. Next time Claude's week runs out with a finished milestone waiting for its review, open `/queue` on your phone: "Next:" names Copilot's pre-review of it.
2. Within a round, the runner's console shows "… pre-review" with Copilot's name.
3. Open that card's page: a pre-review job appears, with any fix tickets Copilot filed.
4. Back on `/queue`, "Next:" has moved on to whatever follows.
5. Pause the factory from the dashboard while it waits: no pre-review starts until you resume.

### 3. Done when, as of now
- **Met:** with Claude at its real limit and a finished milestone waiting, the round starts Copilot's pre-review of the milestone `pre_review_pick` names, the same step the queue page asks (tests; no live case yet: the database holds no pre-review job).
- **Met:** while a project has a ticket that can start, the ticket runs and no pre-review starts (test); lane tickets and queued jobs come in the round's earlier passes, before it.
- **Your check:** the next real Claude week at 100% with a review parked, as in "How to test it".

### 5. Decisions made along the way
- **The standing single-project `runner run` asks the pre-review only when it waits (`wait`), in place of the old `take_tickets and not lane_only` test.** `softfield run`'s turns never wait, so the round's own pass is the only place it runs there. *The lead, on f315-01.*
- **A test that the factory's pause and a project's own pause both hold the pre-review,** beyond D3's two. *The lead, on f315-01.*

### 6. What next
- **Factory:**
  > When Copilot's pre-review starts from `softfield run`, store the queue's plan and mark the project busy as a ticket's turn does, so the queue page and a Ctrl-C treat it like any other job.

### 8. How the work went
- The card named the exact cause from the code and the database (the guard no `project_round` pass could meet), so one lead ticket on Sonnet built it in 6 minutes for $0.47, with no stop.

<!-- runner report -->
<!-- /runner report -->
