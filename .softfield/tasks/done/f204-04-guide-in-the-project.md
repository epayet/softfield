---
id: f204-04-guide-in-the-project
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 4
depends_on: [f121-05-a-project-on-master-not-python, f121-06-a-guide-per-language]
files:
  - runner/config.py
  - runner/setup.py
  - runner/prompts.py
  - runner/instructions/bootstrap.md
  - tests/runner/test_config.py
  - tests/runner/test_setup.py
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_config.py
  - tests/runner/test_setup.py
  - tests/runner/test_prompts.py
---

### Goal
A project in a language Softfield has no guide for carries its own guide, so someone who installed Softfield as a package can set up any kind of project.

### Context
Read D7 in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md` and D7 and "Built" in `.softfield/cards/f121-projects-not-on-main-or-not.md`: f121-06 built the guides and `[project] stacks`. Start from what it built, not from its ticket.
- A package install is read-only, so the setup session can't add a guide to Softfield. It writes it in the project's dot folder, `.softfield/stacks/<name>.md`.
- `runner/instructions/bootstrap.md` tells the setup session that the checks run only Python with uv, and to say the factory can't build another stack. Both stopped being true with F121.

### Done when
- a name in `stacks` is looked up in the project's `.softfield/stacks/` first, then in the package; found in neither, the error names both places
- a project's own guide reaches its developers and its lead jobs in the system prompt, as a packaged one does
- `runner/instructions/bootstrap.md` no longer says Python only: it recommends a stack that suits the idea, and for a language with no guide has the session write a one-page guide in the project, with the `[checks]` lines it uses
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
