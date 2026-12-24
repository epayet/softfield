# Review: F330, Fix tickets that only change tests are always marked tests-only

- **Status:** reviewed in one round on 2026-12-24; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
When Copilot finds something wrong in test files only, the fix ticket now goes to a developer such as Qwen instead of straight to an Opus escalation.
It matches the plan; the card has no mock-up.

### 1. What changed
- The files a fix ticket lists now decide whether it is tests-only, not the label Copilot gave the finding. The same check runs just before a developer starts, so the two can't disagree as they did on f317-03.
- It also holds when Copilot names a file that doesn't exist and the ticket at fault had changed only tests.
- Such a ticket no longer asks for tests that "fail without the change", which a change to tests alone can't do.

### 2. How to test it yourself
1. Nothing to press: it shows the next time Copilot stands in for Claude and finds something in a test file.
2. On the dashboard, open the Queue and find the fix ticket: its name ends in `-tests`.
3. Check that a developer takes it, and that it isn't escalated with 0 attempts.

### 3. Done when, as of now
The card has no list of its own; these are its ticket's.
- **Met:** a finding on a test file, whatever its label, gives a developer a tests-only ticket with the new wording, and it passes the check before work starts (tests).
- **Met:** the same when the named file is missing and the ticket at fault listed only tests (a test).
- **Met:** a finding on a code file, or on code and tests together, still gives an ordinary ticket (tests; the second case was added by this review).
- **Met:** a finding that a test is weak gives the same ticket as before.
- **Your check:** a real one. Copilot has filed no finding since the merge.

### 5. Decisions made along the way
- **A fix of a tests-only ticket gets the new neutral wording too.** f317-03's own repair had given it a sentence of its own; one wording now covers both. *The lead, on f330-01.*

### 6. What next
- **Factory:**
  > When Copilot stands in, its prompts should tell it to name the code file when the code is wrong, never the test that shows it, and to name a test file only when the test itself must change (`CHECKPOINT_STAND_IN` and the pre-review's prompt in `runner/prompts.py`): a fix ticket that lists only tests can't change the code.
  > Simpler: in `runner/prompts.py`, the stand-in checkpoint's and the pre-review's prompts each spell out the two kinds of fix and the answer's JSON; keep that text once and use it in both, about 12 lines fewer.

### 8. How the work went
- The ticket passed first time, and its tests checked real wording and the real pre-flight rule. They missed one case: a finding on a test and a code file together, which must stay an ordinary ticket.

### 9. What clogged the factory line
- This review's first run of the whole test suite took over 10 minutes, in one process, as F331's did. The fix is the first suggestion under 6 in F331's review.

<!-- runner report -->
<!-- /runner report -->
