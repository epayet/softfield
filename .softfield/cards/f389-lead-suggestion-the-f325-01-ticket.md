# Milestone F389: Pre-flight skips runtime files under .softfield/var/

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f389-lead-suggestion-the-f325-01-ticket-start`. Report: [`.softfield/reviews/f389-lead-suggestion-the-f325-01-ticket.md`](../reviews/f389-lead-suggestion-the-f325-01-ticket.md).
> Planted by the owner on 2026-12-10.

## Notes
lead suggestion:  The f325-01 ticket names .softfield/var/runs/state.json, a runtime file git doesn't track, so test_queued_tickets_name_only_what_exists_or_an_earlier_ticket_creates fails in any fresh clone or worktree and only passes in the runner's own folder. Pre-flight should refuse or skip paths under .softfield/var/, and the ticket should name the file without needing it to exist. -- i'm not sure i understand it and whether it's a good idea

## Expected outcome
A ticket may name a file the runner writes while it runs (under `.softfield/var/`) without failing pre-flight where that file is missing, so the test suite gives the same answer in the runner's folder, a terminal session's worktree or a fresh clone.

## Done when
- f389-01 merged: pre-flight skips paths under `.softfield/var/`, every other missing path is still refused.

## Decisions
- D1. **Skip, don't refuse.** Tickets rightly point at run logs (f277-01, bug-69); refusing them would make the lead hide where the evidence is.
- D2. **The fix is in pre-flight, not in f325-01's wording.** Rewording one ticket leaves the trap for the next; f325-01 stays as written.
- D3. **Builds on** `preflight` in `runner/tasks.py`; adds one constant, no new mechanism, nothing to remove.

## Tickets
- f389-01-preflight-skips-runtime-files (lead)
