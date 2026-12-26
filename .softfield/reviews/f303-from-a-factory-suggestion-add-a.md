# Review: F303, A size limit for every Python file, with splits planned, not improvised

- **Status:** review round 1 done on 2026-12-26; five findings fixed by the review, two small ones suggested as cards; ready for your sign-off.

## Sign-off sheet

### In short
A Python file that grows past its limit, or a new hidden import, now stops the ticket at once, and the lead plans the fix with you.
It matches the plan; there was no mock-up, as only the Plant it button's target changes on a page.

### 1. What changed
- Every Python file has a line limit, set per project: 2,000 lines for Softfield's code and 4,000 for its tests. The nine files already over are on a list that can only shrink.
- A file can't import the project's own code inside a function any more. The 22 files that already do keep today's count, which can only go down.
- A ticket that breaks either rule is blocked at once, its work kept. The reason names the file and what it needs, such as "a planned split".
- "Plant it" now works on a seed the lead proposes on a card's thread.

### 2. How to test it yourself
1. Open F303's thread in the planning room and its first seed, "Split the three runner modules…".
2. Press Plant it. At its next pick, the runner makes a new card for it on the board.
3. Go back to F303's thread: that seed says approved, and the other three are still open.
4. Plant the ones you want. I'd put the runner split high on the board: nothing holds those three files until then.

### 3. Done when, as of now
The card has no Done when, so this follows its plan.
- **Met:** both checks run in check-all and in the gates, and pass on main with today's list and counts.
- **Met:** a developer's or a lead's ticket that fails one is blocked at once, with no retry or escalation (tests).
- **Met:** how to split a file, how to fix an import cycle and planning it ahead are written down for the developers, the lead and the planner.
- **Your check:** the three seeds refused on 26 November can be planted. The tests plant one from a card's thread, but no real one has been pressed since the fix.

### 5. Decisions made along the way
- **check-all itself now says "Leave this check failing. Don't split, trim or move code".** Developers are told to fix whatever it reports, so they would have trimmed the file before the block. *The review.*
- **When main itself is over a limit, a developer's ticket waits for main.** Otherwise every ticket after it would be blocked in turn. *The review.*
- **A ticket that made the code better is still blocked, but for the right reason.** Removing a hidden import means lowering a number in `project.toml`, which a developer can't edit; the reason now says so. *The review.*
- **Two waiting tickets of other cards were reworded, f261-04 and f419-02.** Both asked for an import inside a function and would have been blocked. For f419-02 I moved one small function to `runner/config.py`, which F419's plan had ruled out. *The review.*

### 6. What next
- **Factory:**
  - Plant this card's four seeds from its thread; they aren't repeated here.
  - Small fixes:
    > When an escalation's finished work fails the size or imports check, say which file and what it needs in the blocked reason, as other tickets do, instead of "failed check-all" (`_finish_branch` and `_settle_escalation` in `runner/lead_job.py`).
    > Make the imports check see a project whose packages sit under `src/`: `import_problems` in `runner/gates.py` takes only the top folder's name as the project's own, so hidden imports pass there.
    > Make `softfield check-tickets` refuse a ticket whose Context asks for an import of our own code inside a function when the project has `imports_at_top` on: two waiting tickets did, and would have been blocked.
  - Feature ideas:
    > When Softfield sets up a Python project, offer the size limits and the imports check, with the files already over listed for me, so a new project starts with them.
    > Show me which files are closest to their line limit, with how many lines are left, so I can plant a split before a ticket gets blocked.

### 8. How the work went
- Each ticket did what it said, and the faults were between them: one wrote the "don't trim" hint for a retry that the next one removed. The known range now says to follow one failing ticket from start to end.
- A rule that is switched on also applies to tickets already waiting. Nobody had looked at them; the third small fix above would check it.
- f303-01 carried a list of files written a month before it ran. Its replan had this card's two lists taken on the day instead.

### 9. What clogged the factory line
- 44 minutes between f303-01's block and its merge, most of it waiting for the replan's approval. Fix: a ticket says how to make such a list, not what is on it, as f303-01 and f303-04 now do.

<!-- runner report -->
<!-- /runner report -->
