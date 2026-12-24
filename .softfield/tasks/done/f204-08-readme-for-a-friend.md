---
id: f204-08-readme-for-a-friend
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 3
depends_on: [f204-03-softfield-setup, f204-06-service-on-this-computer-only, f204-07-clean-install-proof, f332-01-what-softfield-is]
files:
  - README.md
  - tests/runner/test_cli.py
tests:
  - tests/runner/test_cli.py
---

### Goal
Someone who gets the link to the repo installs Softfield and sets up their first project from the README alone.

### Context
Read D1, D8, D9 and "Tried once by hand" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`. F255 rewrote `README.md` and F332 its opening; this changes only the parts on what you need, installing, configuring and updating, and corrects the known gaps this card closed.
- "Tried once by hand" says which steps worked in an empty home folder, and what uv does by itself. There is no install script in the repo, and nothing on GitHub tests the install: don't mention either.
- It ran on the author's computer, so "never installed on another computer" stays true until the friend has done it.
- Each need links to its own install page (uv, Claude Code, and the optional LM Studio, OpenCode and Docker). Don't copy their instructions.

### Done when
- the install is three commands in one block, in order: install, `softfield setup`, then `softfield init` in a project's folder
- "What you need" says: Linux, or Windows with WSL2 (a Mac was never tried); a Claude subscription; a local model is optional, and what changes without one
- it says any language works, as long as its linter and its tests run from the command line
- it says what `softfield setup` asks and where to change each answer later
- it says how to update and how to uninstall, and that a project keeps its own files
- it says plainly that agents run commands on your computer with your rights, and that the dashboard has no password, with `softfield service install --local` for a shared network
- no known gap that this card or F121 closed is still listed
- the README's command test covers `setup`, and a test checks that its install address is this repo's own on GitHub, as D1 writes it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
