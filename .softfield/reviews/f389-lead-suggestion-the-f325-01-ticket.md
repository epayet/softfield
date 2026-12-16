# Review: F389, pre-flight skips runtime files under .softfield/var/

- **Status:** review round 1 done, no findings, waiting for the owner's sign-off.

### 1. What changed
- The test suite now gives the same answer in the runner's folder, a terminal session's worktree and a fresh clone: a ticket can name a file the runner writes while it runs (a run log, `state.json`) without failing because that file isn't there.
- Every other missing path in a ticket is still refused, as before; the ticket-writing rules say so in one added clause.

### 2. How to test it yourself
1. In a fresh clone (or any worktree), run the test suite: `test_queued_tickets_name_only_what_exists_or_an_earlier_ticket_creates` passes, where before it failed on f325-01's `state.json`.
2. On the dashboard, watch f325-01 when it comes up: it starts without a pre-flight escalation.

### 3. Done when, as of now
- **Met:** f389-01 merged: pre-flight skips paths under `.softfield/var/` (tested with `state.json` in a repo that lacks it), and `docs/gone.md` and a root `var/x.json` are still refused.

### 6. What next
- **Factory:**
  > The runtime folder `.softfield/var/` is spelled out separately in bench.py, cli.py, config.py, copilot.py, push.py, shots.py, review_job.py and tasks.py; give it one constant in config.py and have each of them build on it.

### 8. How the work went
- Your note asked whether the suggestion was a good idea: it was. The ticket stayed as written (D2) and the check now skips only the one gitignored folder, so the next ticket that points at a run log can't fall into the same trap. One lead ticket, first attempt, about 9 lines of code.

<!-- runner report -->
<!-- /runner report -->
