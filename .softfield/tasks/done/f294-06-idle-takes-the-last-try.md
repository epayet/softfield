---
id: f294-06-idle-takes-the-last-try
milestone: f294-this-was-a-suggestion-card-is
agent: lead
difficulty: 5
depends_on:
  - f294-03-no-more-directions
files:
  - runner/loop.py
  - runner/developer_job.py
  - runner/prompts.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_developer_job.py
---

### Goal
When Claude is out and nothing else can start, the oldest attempt 3 waiting for Claude runs anyway. Copilot writes its direction first, as it does a pre-review, and Qwen takes attempt 3 with it. If Copilot can't start, Qwen takes it with the test output alone.

### Context
Read item 4 of ADR 58 in `.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md` and D4 in `.softfield/cards/f294-this-was-a-suggestion-card-is.md`. Then read the factory plan in `runner/loop.py`, where `picked is None` leads to Copilot's pre-review (search `p.pre_review()`), and `pre_review` and `_read_only_review` in `runner/review_job.py`, the pattern for running Copilot read-only within its pace (`router.stand_in(…, paced=True)`). Read `DIRECTION`, `DIRECTED` in `runner/prompts.py` and `split_reset` in `runner/developer_job.py`. `runner/**` is protected: tests first.
- The direction job's role is `direction` and its agent Copilot's id, so past and new direction jobs count together.
- The `last-attempt` rows are those f294-01 queues; they park while Claude is held.

### Done when
- with Claude held, nothing else able to start, one `last-attempt` row parked and Copilot within its pace: one `direction` job by Copilot runs, its reply is written to the ticket's advice file, and attempt 3 runs on Qwen with `prompts.DIRECTED`; the row is finished
- the next-up line names it, and it goes before any pre-review
- the same with Copilot not permitted runs attempt 3 on Qwen with `prompts.RETRY`, and no `direction` job
- a reply holding `reset: true` resets the branch before Qwen's attempt
- with two such rows, the older goes first; with any other work able to start, the rows stay parked
- `prompts.DIRECTION` asks for the advice in the reply, 3–8 lines, and for no file
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
