---
id: f421-01-gates-listed-once
milestone: f421-clean-ups-from-reviews-4
area: factory
difficulty: 1
refactor: true
depends_on: []
files:
  - docs/how-it-works.md
tests:
  - tests/runner/test_cli.py
---

### Goal
`docs/how-it-works.md` stops listing the gates and links the list in `docs/workflow.md`, so the two can't disagree.

### Context
Decision D1 in `.softfield/cards/f421-clean-ups-from-reviews-4.md`.
- `docs/how-it-works.md`, "The queue", step 5 (**Gates**): the 13 bullets under it go. The step becomes one sentence: deterministic checks run in order and stop at the first failure, from protected paths to the whole test suite; the list is step 5 of the per-task loop in `docs/workflow.md`.
- Link it as the page's other links are written, with the anchor of the "Per-task loop" heading: `workflow.md#per-task-loop`.
- `tests/runner/test_cli.py` already checks the links of every page in `docs/`; no test needs a change.
- Leave `docs/workflow.md` as it is, and steps 1 to 4 and 6 to 8 with their numbers.

### Done when
- step 5 of `docs/how-it-works.md` is one sentence with a link to `docs/workflow.md`, and lists no gates
- the rest of the page is unchanged
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 522
gate_failures: []
tokens: 463136
```
