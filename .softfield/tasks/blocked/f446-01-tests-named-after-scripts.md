---
id: f446-01-tests-named-after-scripts
agent: lead
milestone: f446-split-the-six-test-files-over
difficulty: 3
depends_on: []
files:
  - runner/gates.py
  - runner/config.py
  - runner/templates/project.toml
  - .softfield/project.toml
  - AGENTS.md
  - docs/workflow.md
tests:
  - tests/runner/test_gates.py
  - tests/runner/test_config.py
---

### Goal
The `layout` check accepts a test file named after a script, a style sheet or a template, in a project that says so (ADR 68).

### Context
Read `.softfield/adr/68-a-test-file-may-be-named-after-a-pages-script.md`.
- `def layout_problems` in `runner/gates.py` reads `layouts` from `class Checks` in `runner/config.py`: a test folder mapped to one `[folder, suffix]` pair. It becomes a test folder mapped to one or more pairs; the setting takes a pair as today, or a list of pairs.
- A test file passes when any pair has its module. Its problem names what was looked for; with one pair the words stay as they are today.
- `.softfield/project.toml`: `tests/factory_dashboard` gets `factory_dashboard` with `.py`, `factory_dashboard/static` with `.js` and with `.css`, `factory_dashboard/templates` with `.html`. `tests/runner` stays.
- The hint for `layout` in `HINTS`, item 5 of `AGENTS.md`, item 6 of the gates in `docs/workflow.md` and the comment in `runner/templates/project.toml` say the rule in one short sentence each.
- A value that is neither a pair nor a list of pairs is a `ConfigError` that names `layouts`, as the other settings' mistakes are.

### Done when
- with a list of pairs, a test file named after a file of any of them passes, and one that matches none fails, naming the test file
- with one pair, as every project has it today, the check's answers and words are unchanged
- a wrong value stops with a message that names `layouts`
- Softfield's own tree passes the check
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```
