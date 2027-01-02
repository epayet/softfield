---
id: f486-01-mockup-paths-read-where-used
milestone: f486-clean-ups-from-reviews-22
agent: developer
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/proposal.py
  - factory_dashboard/planning.py
tests:
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
The code that reads a mock-up's path sits in the module of the one page that uses it, the proposal's review page.

### Context
D2 in `.softfield/cards/f486-clean-ups-from-reviews-22.md`. A move, nothing else.
- In `factory_dashboard/planning.py`, lines 723 to 740: the comment line `# --- proposal review (f6-08) ---…`, `_MOCKUP_RE`, `_OLD_MOCKUP_RE` with the comment above it, and `def _resolve_mockup_path`. Nothing else in that file uses them.
- Move the two patterns, their comment and the function to `factory_dashboard/proposal.py`, under `router = APIRouter()` and above `def mockup_file`, word for word. Add `import re` there and take the two names out of its import from `factory_dashboard.planning`.
- Remove the `# --- proposal review (f6-08) ---…` line: what stays under it, `def _adr_waits`, is the desk's too.
- **Leave `_ADR_NUMBER`, `_adr_waits` and `import re` in `factory_dashboard/planning.py`:** the desk uses all three.
- No test imports the moved names, so no test file needs a change.

### Done when
- `_MOCKUP_RE`, `_OLD_MOCKUP_RE` and `_resolve_mockup_path` are in `factory_dashboard/proposal.py` only, unchanged
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
