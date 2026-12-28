---
id: f440-08-milestones-short-keys
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: [f440-02-page-plate-on-runs, f428-02-milestones-read-once]
files:
  - factory_dashboard/milestones.py
  - factory_dashboard/templates/milestones.html
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
The Milestones page names each card by its short key, F314, in the table and under the charts.

### Context
The picture to build is Proposed under "/milestones" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `def _short` in `factory_dashboard/milestones.py` gives the short key. The template and the four chart functions print the whole key in capitals today.
- The link still goes to the whole key: only the words change.

### Done when
- the table's first column reads F314 for `f314-if-copilot-has-pacing-logic-it`, and M4 for `m4`; its link is unchanged
- the four charts' labels are the same short keys
- the pass rate is a whole percent under the heading First time
- the page plate opens the page, and the table's panel has no heading of its own
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 3925
gate_failures: ['mypy', 'task-tests']
tokens: 2816760
```
