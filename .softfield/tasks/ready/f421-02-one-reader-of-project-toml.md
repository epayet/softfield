---
id: f421-02-one-reader-of-project-toml
milestone: f421-clean-ups-from-reviews-4
area: factory
agent: lead
difficulty: 3
refactor: true
depends_on: []
files:
  - runner/config.py
  - tests/runner/test_config.py
tests:
  - tests/runner/test_config.py
  - tests/runner/test_shots.py
  - tests/runner/test_stacks.py
  - tests/runner/test_look.py
---

### Goal
The six functions of `runner/config.py` that read a project's `project.toml` open and parse it through one helper.

### Context
Decisions D2 and D3, and the table of how each function fails today, in `.softfield/cards/f421-clean-ups-from-reviews-4.md`.
- In `runner/config.py`: `def project_name`, `def project_main`, `def project_stacks`, `def project_checks`, `def project_shots` and `def project_run`.
- The helper is `_project_toml(repo)`: the whole file as a dict; None when there is no file; `ConfigError` reading `.softfield/project.toml: <why>` for any other `OSError` or `ValueError`.
- `project_name` and `project_main` never fail: they catch the `ConfigError` and fall back as today.
- `project_stacks` still tells no file (no guides) from no key (`python`); `project_shots` and `project_run` still tell no table (None) from an empty one (an error).
- `read_tables` stays as it is: `load_config` needs the file, and its missing-file error is caught by its callers.

### Done when
- `project.toml` is parsed in two places only in `runner/config.py`: the helper and `read_tables`
- with no file, broken TOML or a file that isn't UTF-8, `project_name` gives the folder's name and `project_main` gives `main`
- with broken TOML, `project_stacks`, `project_checks`, `project_shots` and `project_run` each raise a `ConfigError` naming the file; with no file, each answers as today
- a test in `tests/runner/test_config.py` pins those cases for the six functions; existing tests keep their assertions
- the listed `tests:` pass after the change, and the existing ones before it
- all gates pass (see `docs/workflow.md`)
