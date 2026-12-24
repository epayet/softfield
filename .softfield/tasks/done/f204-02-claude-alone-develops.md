---
id: f204-02-claude-alone-develops
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 5
depends_on: []
files:
  - runner/config.py
  - runner/developer_job.py
  - runner/loop.py
  - tests/runner/test_config.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_loop.py
tests:
  - tests/runner/test_config.py
  - tests/runner/test_developer_job.py
---

### Goal
A machine with Claude and no local model runs developer tickets. When Claude's usage limit refuses an attempt and nobody else can take it, the ticket waits for the reset and loses no attempt.

### Context
Read D4 and D5 and "What was found" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- `load_config` in `runner/config.py` needs `[local_model]` today, even when no agent is local.
- In `runner/developer_job.py`, `_develop` returns the refused run when no other agent is left, and `run_task` judges it as an attempt that changed no file. Three refusals use up the ticket.
- How a last attempt already waits for Claude: `_last_attempt_hold` and `_park_direction` in `runner/developer_job.py`, `claude_hold` in `runner/waits.py`, and `call_claude` in `runner/session.py` for a lead job's wait. Reuse one of these; don't add a second way to wait.
- `route` in `runner/router.py` gives a developer ticket to the first cloud agent left even when its allowance says no, if no local agent is listed. On a Claude-alone machine that ignores the owner's reserves: the ticket must wait there too.

### Done when
- a machine file with no `[local_model]` table loads when no agent is local; with a local agent and no table, the error names `[local_model]`
- with Sonnet the only developer, an attempt refused by a usage limit leaves the ticket's attempt count as it was, the job is recorded as refused, and the ticket runs again after the reset
- with Sonnet the only developer and Claude past the owner's reserve, the developer ticket isn't started, and the idle line says it waits for Claude
- while it waits, another ticket or project that can run does
- a machine with a local developer behaves exactly as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
