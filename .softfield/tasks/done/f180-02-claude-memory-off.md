---
id: f180-02-claude-memory-off
milestone: f180-how-does-one-mould-their-taste
difficulty: 3
depends_on: []
agent: lead
files:
  - runner/claude.py
  - runner/setup.py
  - runner/instructions/lead.md
  - tests/runner/test_claude.py
tests:
  - tests/runner/test_claude.py
---

### Goal
Claude jobs the runner starts no longer read or write Claude Code's own per-folder memory, and the one lesson it holds moves into `lead.md`.

### Context
Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D9 and `.softfield/adr/59-the-factory-remembers-what-you-approve.md` item 6. Write the test first.
- `claude_env` in `runner/claude.py` builds every job's environment. The setup job's command is built in `runner/setup.py`: check that it goes through the same environment, or give it the switch too.
- Find the switch Claude Code reads to turn auto memory off (an environment variable such as `CLAUDE_CODE_DISABLE_AUTO_MEMORY`) in Claude Code's own documentation, and use the name it gives. If no switch exists, change nothing and say so in your final message.
- The lesson, for `runner/instructions/lead.md`'s "Planning room" section, as one bullet: a mock-up's pictures are plain HTML in the file; its script only adds behaviour, inside a function, and never declares a browser global (`top`, `parent`, `name`, `status`, `location`, `self`, `length`) at the top level. A planner job can't open a browser, so its reply says when a mock-up wasn't opened in one (F194, 2026-11-02: a top-level `const top` blanked the whole mock-up).

### Done when
- every Claude job's environment carries the switch with the value that turns auto memory off, and the rest of the environment is as before
- the setup job's Claude gets it too
- `lead.md`'s "Planning room" has the lesson, and `tests/runner/test_prompts.py` still passes
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
