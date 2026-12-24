---
id: f204-03-softfield-setup
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 6
depends_on: [f204-01-any-local-model, f204-02-claude-alone-develops]
files:
  - runner/setup.py
  - runner/cli.py
  - runner/config.py
  - runner/templates/factory.toml
  - runner/templates/owner.md
  - tests/runner/test_setup.py
  - tests/runner/test_cli.py
tests:
  - tests/runner/test_setup.py
  - tests/runner/test_cli.py
commands: [claude auth status]
---

### Goal
`softfield setup` makes a new computer ready: it checks what is installed, asks at most three questions, and writes the machine's settings.

### Context
Read D2, D3 and D4 in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`. The worked examples: `doctor` and `Finding` in `runner/setup.py` for the checks, `setup` in `runner/notify.py` for writing the machine file, `_machine_command` in `runner/cli.py` for a command outside any project.
- The settings to write: `tests/fixtures/softfield-machine.toml` shows every table. The template carries only what a newcomer needs, each line with a plain comment: no history of the author's tests, no ADR numbers, no Ollama Cloud agents.
- `claude auth status` exits 0 when logged in and 1 when not (https://code.claude.com/docs/en/cli-reference).
- LM Studio lists its models at `<base_url>/v1/models`; its default address is `http://127.0.0.1:1234`. Every outside call goes through one function the tests replace.
- `~/.config/softfield/owner.md` replaces the author's opinions whole (`author_override` in `runner/config.py`). The neutral one is a page of at most 25 lines: what the lead asks you for, plain words, push back, and an invitation to add your own.
- **Never write over an existing machine file or `owner.md`.**

### Done when
- on a machine with no settings, `softfield setup` lists each need as found or missing with how to get it: git and its name and email, uv, Claude Code and its login (needed); OpenCode, a local model, Docker (optional, with what each brings)
- it asks who develops, whose opinions to start from and where the copies go, each with a default Enter takes; a local model is offered only when OpenCode is installed and LM Studio answers with at least one model
- it writes `factory.toml` in the shape chosen, and both shapes load with `load_config` over a fresh project's `project.toml`
- `--developer claude`, `--developer local --model <name>`, `--opinions mine|author` and `--backup <folder>` answer the questions, and with all three answered nothing is asked; without a terminal and with one missing, it says which flag to give and writes nothing
- with a machine file already there, it changes nothing, runs the checks and says so
- it ends with what to do next: `softfield init` in a project's folder, and `softfield notify setup` for the phone
- `softfield init`, `doctor` and `run` on a machine with no settings say to run `softfield setup` first, not a missing key
- a bare `softfield` lists `setup` first in its guide
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
