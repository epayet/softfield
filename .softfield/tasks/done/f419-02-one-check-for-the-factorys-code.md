---
id: f419-02-one-check-for-the-factorys-code
milestone: f419-clean-ups-from-reviews-3
area: factory
difficulty: 3
refactor: true
depends_on: []
files:
  - factory_dashboard/card.py
  - factory_dashboard/sheet.py
  - factory_dashboard/reports.py
tests:
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_reports.py
---

### Goal
The card page, the review sheet and the reports ask `factorys_own` whether a folder holds the factory's code, in place of their own three copies of the check.

### Context
Decisions D1 and D2 in `.softfield/cards/f419-clean-ups-from-reviews-3.md`.
- `def factorys_own` in `runner/config.py` is the function to call (F303's review moved it there, so all three files can import it at the top). **`runner/` is protected: import it, don't change or move it.**
- `factory_dashboard/card.py`: `def _is_factory` goes; its one caller (`factory = _is_factory(repo)`) calls `factorys_own`. Import it at the top.
- `factory_dashboard/sheet.py`: the three-part `if` in `def _factory_project` becomes `factorys_own(Path(repo))`. Import it at the top. The loop, its `contextlib.suppress` and the fallback stay.
- `factory_dashboard/reports.py`: the `if` in `def factory_repo` becomes `factorys_own(repo)`. Import it at the top: an import of our own modules inside a function fails the `imports` check (ADR 55).
- The existing tests already guard all three; no test needs a change.

### Done when
- `_is_factory` is gone, and no file in `factory_dashboard/` looks for `runner/loop.py` in a folder itself
- a factory idea still plants on the project that holds the factory's code, a card's pictures still link to the factory's own pages, and the reports page still finds its written reports
- a project whose folder is missing, or that has none, is still passed over
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: BLOCKED: needs-file
attempts: 3
tokens: 686812
logs: .softfield/var/runs/20261226-165932/f419-02-one-check-for-the-factorys-code
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
