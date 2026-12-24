# Review: F345, Why a checkpoint runs on Opus one time and Sonnet the next

- **Status:** reviewed in one round on 2026-12-24; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
A checkpoint's start line in the runner's log now says why that model was picked, so you no longer have to ask.
It does what the plan says, after two small fixes by this review; the card has no mock-up.

### 1. What changed
- Sonnet's line now reads `▶ [claude-sonnet] checkpoint · another model than the authors (local-qwen3.6-35b-a3b)`. When Sonnet wrote one of the merges, you see Opus there, with Sonnet among the authors.
- When Copilot stands in for Claude, its line says so, with Claude's limit, how much of Copilot's month is used, and who wrote the merges.
- The rule that picks the model is the same, and so is every other job's start line.

### 2. How to test it yourself
1. Leave the runner's log open until the next checkpoint: its `▶` line ends with the reason.
2. On the dashboard, open Jobs and tap that checkpoint: "Routing" gives the same reason.

### 3. Done when, as of now
- **Met:** the start line says why the agent was picked and names the merges' authors, for Claude's checkpoint, a stand-in's and a shadow's (tests on the log a run prints).
- **Met:** the other jobs' start lines and the reason saved with each job are unchanged (tests).
- **Your check:** a real line. No checkpoint has run since the merge.

### 5. Decisions made along the way
- **The line keeps the router's own words, "another model than the authors (…)".** The ticket's example was "reviews merges by …, so another model", and it allowed either. The log and the job's page now say the same thing. *The lead, on f345-01.*
- **The turn that repairs a checkpoint's ticket gives no reason.** It carries on the same checkpoint, whose first line already gave it. *The review.*

### 6. What next
- **Factory:**
  > When a ticket changes what the runner prints, its `tests:` include one that reads the log of a whole run, not only the function that words the line (`runner/instructions/task-writing.md`).
  > Simpler: remove the checkpoint's shadow from `runner/review_job.py` (`shadow_checkpoint`, `_shadow`) and its tests: it ran once, on 2 October, and the bench replaced it (ADR 16 item 10); about 50 lines of code less, plus its tests.

### 8. How the work went
- The ticket passed first time, but it listed only the test file of the wording function. All its tests would have passed with the reason missing from the log. The review added checks on the printed log for all three kinds of checkpoint.
- The tests' example reasons were shorter than the saved ones, which name Copilot twice, so its line would have repeated the name. The examples now follow a real record.

<!-- runner report -->
<!-- /runner report -->
