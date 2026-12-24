---
id: f420-04-a-stopped-attempt-keeps-its-conversation
milestone: f420-now-that-that-we-can-safely
difficulty: 5
depends_on: [f420-02-pause-stops-the-job-in-hand]
files:
  - runner/local_model.py
  - runner/developer_job.py
  - runner/session.py
  - runner/state.py
  - runner/prompts.py
  - docs/workflow.md
tests:
  - tests/runner/test_local_model.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_session.py
agent: lead
commands: [opencode run, opencode --version]
area: factory
---

### Goal
A developer's attempt the owner stopped (Pause, Skip, Run this now) goes on in the same OpenCode conversation, so what the model had read and thought isn't lost.

### Context
- Read D7 of `.softfield/cards/f420-now-that-that-we-can-safely.md`, and "Later" in `.softfield/cards/f381-i-want-the-ability-to-skip.md`.
- **Measure first.** OpenCode's CLI page (https://opencode.ai/docs/cli/, read 2026-12-24) doesn't list the flags of `opencode run`: read `opencode run --help`, then try it once on the local model with a tiny read-only prompt, stopped and carried on by its session id. If the installed version can't carry a session on with a new message, `--format json` and `-m`, build nothing: write what you found under "Found while planning" in the card and end there.
- `run_opencode` and `OpencodeAdapter` in `runner/local_model.py` ignore `JobSpec.resume`. `stream_facts` reads the session id from the attempt's log, and a stopped attempt's log is on disk: `call_claude` in `runner/session.py` reads a stopped Claude job's session the same way.
- `_recover` keeps a stopped attempt's number in `state.skipped_attempts`; `run_task` in `runner/developer_job.py` reads it and sends `prompts.PAUSED`.
- The machine's context is about 130k tokens and an attempt peaks at 67k to 130k, all re-read at the resume: `stuck` in `runner/local_model.py` must not take that for a stall sooner than it does for a new attempt.

### Done when
- a stopped local attempt's session id is kept, in its job's row and in the state, and survives a restart of the runner
- its next go on the same agent carries that session on, with a short prompt saying the owner paused it, which files are changed on the branch, and to carry on; it doesn't send the whole ticket again
- on another agent, with no session id, after a reset of the branch, or when the ticket's file changed since the stop, it starts a new conversation with today's prompt
- a session OpenCode can't carry on (it ends with an error before any step) falls back to a new conversation in the same attempt, costing none
- the time limit and the no-edit limit start anew at the resume, as for a new attempt today
- a finished attempt that only has its gates to run again, and a Ctrl-C or a crash, behave as today
- the card's "Found while planning" says what the trial measured: the seconds before the first step, resumed and new
- `docs/workflow.md`'s paragraph on Skip says a developer goes on in the same conversation
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
