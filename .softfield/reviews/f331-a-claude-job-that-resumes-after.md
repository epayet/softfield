# Review: F331, Resumed Claude jobs write their files where their first prompt said

- **Status:** reviewed in one round on 2026-12-24; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
A Claude job stopped part-way now writes its files where it was first told to, and the runner reads them there.
It does what the plan says, plus two cases the plan missed, fixed by this review; the card has no mock-up.

### 1. What changed
- An escalation stopped by a limit no longer loses its decision when it resumes, as f199-02 and f256-02 did on 26 November.
- A checkpoint you skip, or that a Ctrl-C stops, keeps its findings when it resumes. Before the review's fix, its merges were marked as checked with the findings unread.
- A review that wrote its findings just before a limit no longer stops as "output unusable" when it resumes.

### 2. How to test it yourself
1. Nothing to press: it shows the next time a limit stops an escalation part-way.
2. On the dashboard, open Jobs and find that escalation: a first job marked "parked", then a second one that passed.
3. Open its ticket: it is done, requeued or blocked for a reason the escalation gave, not blocked because "the escalation ended with no decision".

### 3. Done when, as of now
The card has no list of its own; these are its ticket's.
- **Met:** no prompt tells a job to move its files to another folder.
- **Met:** an escalation parked by a limit and resumed in a new run has its decision read (a new test).
- **Met:** a resumed review's findings are still found in the earlier run's folder, now also when they were written before the limit (tests).
- **Your check:** a real escalation. None has been parked and resumed since the merge.

### 5. Decisions made along the way
- **The runner remembers where a checkpoint writes from its start, not only when a limit parks it.** The card said the removed note helped no job, but it did help an interrupted checkpoint. Bringing the note back would have broken escalations again. *The review.*
- **A resumed review round takes its newest findings file, whatever its age.** The runner used to ignore one written before the resume. *The review.*

### 6. What next
- **Factory:**
  > The review's prompt should name the test command with the project's test workers, as check-all already runs it: `check_line` in `runner/prompts.py` leaves out `worker_args`, so F331's review ran the whole suite in one process, 11 minutes instead of about 5.
  > When a card removes something because no job needs it, the planner lists each kind of job and each way it can stop (a limit, a Ctrl-C, a skip) with where its files are read, so the ticket tests them all (`runner/instructions/task-writing.md`).

### 8. How the work went
- The ticket passed first time and was built exactly as written. Both problems came from one sentence in the card, that only the review's file is read in the new run's folder; nobody had checked it for a job stopped by anything other than a limit.

### 9. What clogged the factory line
- This review's first run of the whole test suite took 11 minutes, in one process. The fix is the first suggestion under 6.

<!-- runner report -->
<!-- /runner report -->
