---
id: f446-14-remove-two-scratch-files
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 1
depends_on: []
finding: f446-split-the-six-test-files-over-F1
commands: [rm factory_dashboard/templates/_queries_tmp.py, rm tests/factory_dashboard/conftest_queries_unused.tmp]
files:
  - factory_dashboard/templates/_queries_tmp.py
  - tests/factory_dashboard/conftest_queries_unused.tmp
tests:
  - tests/factory_dashboard/test_away.py
---

### Goal
The two scratch files f446-04 left on main are gone.

### Context
`factory_dashboard/templates/_queries_tmp.py` and `tests/factory_dashboard/conftest_queries_unused.tmp` each hold one comment line saying they were made by mistake and nothing reads them. The review searched the repo: no file names either. Delete both with the two `rm` commands this ticket allows; change nothing else.

### Done when
- neither file is in the repo, and no other file changed
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
