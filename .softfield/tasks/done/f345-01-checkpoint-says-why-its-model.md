---
id: f345-01-checkpoint-says-why-its-model
milestone: f345-why-is-sometimes-the-checkpoint-done
depends_on: []
agent: lead
difficulty: 1
area: factory
files:
  - runner/console.py
  - runner/session.py
  - runner/review_job.py
tests:
  - tests/runner/test_console.py
---

### Goal
A checkpoint's start line in the runner's log says why its agent was picked, so the owner can see why one checkpoint runs on Opus and the next on Sonnet without asking.

### Context
- Read "What we know" and D1 in `.softfield/cards/f345-why-is-sometimes-the-checkpoint-done.md`.
- The pick and its reason come from `runner/router.py` (`route`, `_reviewer`, `stand_in`); the reason is already stored as `jobs.routing_reason`, but `console.start` in `runner/console.py` prints only `▶ [agent] what`.
- Where a checkpoint starts: `runner/session.py` (the `s.log(console.start(agent, what))` that has `reason` from `routed or first_agent(...)` beside it) and `runner/review_job.py` `_read_only_review` (the stand-in and the shadow, `reason` in hand).
- Today's line: `▶ [claude-sonnet] checkpoint`. Wanted, from job 3151's reason: `▶ [claude-sonnet] checkpoint · reviews merges by local-qwen3.6-35b-a3b, so another model`. A plain rewording of the router's reason is fine; keep it one line.

### Done when
- a checkpoint's start line (Claude's, a stand-in's, a shadow's) ends with ` · ` and why that agent was picked, in plain words naming the merges' authors
- every other job's start line is unchanged
- `jobs.routing_reason` is unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
