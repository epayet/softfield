---
id: f204-05-which-softfield
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/cli.py
  - tests/runner/test_cli.py
tests:
  - tests/runner/test_cli.py
---

### Goal
A bare `softfield` says which commit it runs, on a computer that installed it from GitHub too, so a problem can be reported with it.

### Context
Read `_guide` in `runner/cli.py`: outside a git checkout it prints "a folder outside git".
- A tool installed from a git address keeps the commit in its package metadata: `importlib.metadata.distribution("softfield").read_text("direct_url.json")`, key `vcs_info.commit_id` (Python's "direct URL" standard, PEP 610). An editable install has the file without `vcs_info`.

### Done when
- installed from GitHub, the first line reads "Softfield 0.1.0 on <the commit's first 9 characters>" followed by its folder
- from a checkout, it names the checkout's commit, as today, with the version before it
- with neither, it prints the version alone and never fails
- `softfield --version` prints the same words, without the folder
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
