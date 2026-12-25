---
id: f204-11-init-says-claude-asks-for-a-folder
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 1
depends_on: [f204-10-only-the-service-needs-systemd]
files:
  - README.md
  - runner/setup.py
  - runner/cli.py
  - tests/runner/test_setup.py
tests:
  - tests/runner/test_setup.py
---

### Goal
Before `softfield init` opens Claude, it says that Claude may ask about a folder outside the project, which folder that is, and that yes is the right answer.

### Context
Read "Fourth replan of 2026-12-24" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`: a first install on a Mac stopped at Claude's question "Adding a new directory", on a long path nobody had announced.
- The folder is `config.INSTRUCTIONS`, passed with `--add-dir` by `claude_command` in `runner/setup.py`. `init` prints `setup.NEXT` just before, in `runner/cli.py`.
- The `--add-dir` stays: the setup guide sends Claude to other pages in that folder.
- `test_init_runs_claude_as_a_child_and_says_how_to_finish_when_left_early` in `tests/runner/test_setup.py` shows how to run `init` with a stand-in for Claude.

### Done when
- `softfield init`, just before it opens Claude, prints in plain words that Claude may ask to add a folder, the folder's full path as Claude will show it, that it holds Softfield's own instructions, and to answer yes
- `softfield init --no-claude` doesn't print it
- README, "Your first project": one sentence says the same, and that the folder is inside uv's own tools folder, which is where `uv tool install` puts Softfield
- the arguments given to `claude` are unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
