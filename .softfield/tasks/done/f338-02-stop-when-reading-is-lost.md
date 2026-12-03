---
id: f338-02-stop-when-reading-is-lost
milestone: f338-a-quarter-of-developer-attempts-still
depends_on: [f338-01-plain-stop-at-20]
agent: lead
difficulty: 4
area: factory
files:
  - runner/local_model.py
  - runner/developer_job.py
tests:
  - tests/runner/test_local_model.py
  - tests/runner/test_developer_job.py
---

### Goal
A developer attempt whose window is cut before its first edit is stopped at the end of that step, and its retry is told which files it read whole and to read them in parts.

### Context
- Read "What we know" and D2 in `.softfield/cards/f338-a-quarter-of-developer-attempts-still.md`. The shape to catch, from f327-01's attempt 1: step prompts of 15,334, 100,277, then 83,751, 20,529, 60,054 tokens, with no edit. f194-01: 13,492, 49,726, 130,133, then 23,797. f199-05: 14,375, 104,180, then 63,999.
- In `runner/local_model.py`: `parse_events` (a `step_finish` event's `part.tokens.input` is that step's prompt), `stream_facts`, `stuck`, `STOP_REASONS`, `stop_reason`, `run_opencode` and its `tick`. In `runner/developer_job.py`: `STOPPED_GATE`, `STOPPED_OUTPUT` and where it is formatted.
- A `read` tool event's `part.state.input` holds `filePath` and, when given, `offset` and `limit`; its `part.state.metadata` or output holds `totalLines` (see any `opencode-1.jsonl` under `.softfield/var/runs/20261201-174207/f327-01-planted-plate-keeps-your-words/`).
- `STOP_LOST = "stopped: lost what it read"` joins `STOP_REASONS`; the pages already show a job's note as it is, so nothing changes there.

### Done when
- an attempt with no edit whose latest finished step's prompt is under 80% of the largest earlier step's is stopped at that tick with `STOP_LOST`; the three shapes above are stopped at the first shrinking step
- an attempt that has made an edit is never stopped by this rule; an attempt whose prompts only grow isn't either
- the retry's stopped output for `STOP_LOST` names each file the attempt read whole (a `read` with neither `offset` nor `limit`, `totalLines` over 400) with its length, and says "read only the parts you need: Grep for a name, then Read with offset and limit"; the other stop reasons keep today's words
- a stopped attempt keeps its thinking file, as the other stops do
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
