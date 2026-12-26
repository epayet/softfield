---
id: f204-15-an-agents-thinking-effort
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/agents.py
  - runner/config.py
  - runner/claude.py
  - runner/settings.py
  - runner/templates/factory.toml
tests:
  - tests/runner/test_config.py
  - tests/runner/test_claude.py
  - tests/runner/test_settings.py
---

### Goal
An agent's settings can say how hard it thinks: `effort = "high"` under `[agents.claude-opus]`, passed to Claude Code on each of its jobs.

### Context
Read D14 and "Follow-up of 2026-12-25" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- Today no job says an effort: `run_claude` in `runner/claude.py` passes `--model` only. `co_author` on `Agent` (`runner/agents.py`, read by `_agent` in `runner/config.py`) is the example of an optional agent setting.
- Claude Code's flag is `--effort <level>`, with `low`, `medium`, `high`, `xhigh` and `max` (https://code.claude.com/docs/en/cli-reference). It also takes `ultracode`, which is left out here.
- The variable `CLAUDE_CODE_EFFORT_LEVEL` wins over the flag (https://code.claude.com/docs/en/model-config), so one set in the owner's shell would silently replace the setting: a job whose agent has an effort runs without that variable. `claude_env` is where variables are taken out.
- Without an effort, the command and its environment stay exactly as today.

### Done when
- a Claude agent with an `effort` runs its jobs with `--effort` and that level, a resumed job too, and without `CLAUDE_CODE_EFFORT_LEVEL`
- an agent without one runs as today, and so does the allowance probe
- a level that isn't one of the five is refused when the settings load, naming the agent and the five levels
- an `effort` on an agent that isn't Claude Code's is refused too, saying only Claude Code takes one: it is never silently ignored
- `softfield config` shows an agent's effort beside its model when it has one
- the packaged settings show the line, commented out, under both Claude agents, with what it does in plain words
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
