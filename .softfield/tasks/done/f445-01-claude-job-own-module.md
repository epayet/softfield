---
id: f445-01-claude-job-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 5
max_diff: 6000                      # a move counts its lines twice: removed and added
depends_on: []
commands: [cp, sed -i]
files:
  - runner/session.py
  - runner/claude_job.py
  - runner/waits.py
  - runner/developer_job.py
  - runner/lead_job.py
  - runner/review_job.py
  - runner/planner_job.py
  - runner/milestone.py
  - runner/bench.py
  - runner/loop.py
  - .softfield/project.toml
tests:
  - tests/runner/test_session.py
  - tests/runner/test_claude_job.py
  - tests/runner/test_bench.py
  - tests/runner/test_planner.py
---

### Goal
Running one Claude job (its prompts, its retries and waits, parking it, the expired login, its notes) lives in `runner/claude_job.py`, with its tests in `tests/runner/test_claude_job.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9). The worked example is F290: `git log --stat --grep=f290-02`.
- To move from `runner/session.py`: `def call_claude`, `def _park`, `class Parked`, `def _record_readings`, `def _note_unread`, `def _note_summary`, `def _process_note`, `def _brief`, `def claude_live_update`, `def _login_asked`, `def _login_expired`, with the constants only they or the modules above use: the resume, partial, parked, interrupted and skipped prompts and notes, `ON_THIS_BRANCH` and `ON_ANOTHER_BRANCH`, `UNSURE_LIMIT_RETRIES`, `TRANSIENT_WAITS`, `NOTE_FILE`, `PROCESS_NOTE_MAX` and the `LOGIN_` family.
- What stays, being shared with the queue's rows or the recovery: `SUPPORT`, `QUEUED`, `LAST_ATTEMPT` and its neighbours, `SKIPPED_CAUSE`, `PARKED_REASON`, `FIVE_HOUR_HELD`, `def _free_branch`, `def park_row`, `def wait_for_claude`, `def _end_in_flight`.
- `def close_session` stays for this ticket (f445-02 moves it): it reaches `call_claude` by an import inside the function, in place of the one of `runner/report.py` it has, which goes to the top. `runner/session.py`'s count in `[checks.imports_in_functions]` stays 4.
- D4: `call_claude` is patched on `session` in `tests/runner/test_bench.py` and `tests/runner/test_planner.py`: the callers reach it as `claude_job.call_claude()` and the tests patch it there. `runner/milestone.py` keeps its from-import, from the new module.
- For a long move, `cp` the file and delete line ranges with `sed -i 'A,Bd' <file>`; check with `git diff --stat`.
- D7: `runner/session.py` lands at about 1,800 lines, so it leaves `over_limit` in `.softfield/project.toml`. Then D8 for each moved name.

### Done when
- `runner/claude_job.py` holds those functions and imports none of the job modules, `runner/waits.py` or `runner/loop.py`
- `runner/session.py` is under 2,000 lines and off `over_limit`
- the tests about `call_claude`, parking and the login item are in `tests/runner/test_claude_job.py`, none renamed or edited beyond imports and patch targets
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` or `class` beside `runner/session.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
