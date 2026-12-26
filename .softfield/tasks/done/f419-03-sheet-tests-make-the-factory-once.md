---
id: f419-03-sheet-tests-make-the-factory-once
milestone: f419-clean-ups-from-reviews-3
area: factory
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
One helper makes the folder that holds the factory's code, and the nine tests that write it by hand call it.

### Context
All in `tests/factory_dashboard/test_sheet.py`, a long file.
- Add `_factory_repo(tmp_path: Path) -> Path` just after `def _make_plant_request`: it makes `tmp_path / "factory_repo"` with `runner/loop.py` and `factory_dashboard/app.py` in it, and returns the folder. Import `Path` from `pathlib` at the top of the file.
- The nine copies are the five lines starting `factory_repo = tmp_path / "factory_repo"`, in the tests between `test_factory_idea_uses_factory_project_when_it_has_the_code` and `test_idea_with_empty_text_matches_no_request`. Each becomes `factory_repo = _factory_repo(tmp_path)`.
- **Change only those five lines in each test:** the rest of the set-up and every assertion stay as they are.

### Done when
- `tmp_path / "factory_repo"` is written once in the file, in the helper, and nine tests call `_factory_repo(tmp_path)`
- no test is removed, renamed or loses an assertion
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 899
gate_failures: []
tokens: 783767
```
