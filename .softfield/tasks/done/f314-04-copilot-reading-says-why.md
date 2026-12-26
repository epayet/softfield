---
id: f314-04-copilot-reading-says-why
milestone: f314-if-copilot-has-pacing-logic-it
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/copilot.py
tests:
  - tests/runner/test_copilot.py
---

### Goal
When Copilot's month can't be read after a job, the run says why instead of dropping the reading in silence.

### Context
Read "Copilot's reading stopped (2026-12-01)" in `.softfield/cards/f314-if-copilot-has-pacing-logic-it.md`: the cause was the owner's gh command, now fixed, and readings are back. `quota_reading` in `runner/copilot.py` runs `gh api --method GET /copilot_internal/user` after each job and returns None on any failure: a non-zero exit, a timeout, or an answer missing `quota_snapshots.chat.percent_remaining` or `quota_reset_date`. `CopilotAdapter.run` then records no reading and leaves no trace. The answer's shape is `QUOTA` in `tests/runner/test_copilot.py`. Readings are recorded by `_record_readings` (`runner/session.py`), called from `_read_only_review` in `runner/review_job.py`; that is where the run's notes can take the line.

### Done when
- when the month can't be read, the job's result carries one line saying why: gh's exit code and the first line of its stderr, the missing key, or the timeout
- the run's notes show it as "Copilot's month wasn't read: <why>"
- a good reading is recorded as before, with no note
- the listed `tests:` pass, and fail without the change

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
