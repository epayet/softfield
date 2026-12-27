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
  - docs/workflow.md
tests:
  - tests/runner/test_gates.py
  - tests/runner/test_config.py
---

### Goal
The `layout` check can read a list of module folders for a test folder, so a project may let a test file be named after a script, a style sheet or a template (ADR 68). Softfield's own setting doesn't change yet.

### Context
Read `.softfield/adr/68-a-test-file-may-be-named-after-a-pages-script.md`.
- **Leave `.softfield/project.toml` and `AGENTS.md` as they are.** `check-all` runs the released code, from before this ticket, on this branch's settings: the old code can't read a list of pairs, so `layout` would fail for every dashboard test file. The next ticket, f446-02, changes both once this one is released.
- `def layout_problems` in `runner/gates.py` reads `layouts` from `class Checks` in `runner/config.py`: a test folder mapped to one `[folder, suffix]` pair. It becomes a test folder mapped to one or more pairs; the setting takes a pair as today, or a list of pairs.
- A test file passes when any pair has its module. Its problem names what was looked for; with one pair the words stay as they are today.
- The hint for `layout` in `HINTS`, item 6 of the gates in `docs/workflow.md` and the comment in `runner/templates/project.toml` say the rule in one short sentence each.
- A value that is neither a pair nor a list of pairs is a `ConfigError` that names `layouts`, as the other settings' mistakes are. So is a `layouts` that is no table, which crashes with an `AttributeError` today.

### Done when
- with a list of pairs, a test file named after a file of any of them passes, and one that matches none fails, naming the test file
- with one pair, as every project has it today, the check's answers and words are unchanged
- a wrong value, or a `layouts` that is no table, stops with a message that names `layouts`
- `.softfield/project.toml` is unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
