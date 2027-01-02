---
id: f215-02-theme-rule-without-grid
milestone: f215-i-m-not-a-fan-of
agent: lead
difficulty: 1
depends_on: [f215-01-floor-without-grid]
files:
  - .softfield/project.md
  - .softfield/cards/f81-assess-the-current-ui-state-of.md
tests:
  - tests/factory_dashboard/test_dashboard.py
---

### Goal
The factory theme's rule stops naming a grid, so new pages and mock-ups don't bring it back.

### Context
The owner, 2026-11-04, on `.softfield/cards/f215-i-m-not-a-fan-of.md`: "I'm not a fan of the grid like background". The rule moved to `.softfield/project.md` with F180; the author's default preferences hold nothing about it, so leave them alone.
- `.softfield/project.md`, the "Factory theme" bullet: "thin rules and a faint grid, corner ticks" becomes "thin rules (no grid on the floor: owner, 2026-11-04, F215), corner ticks".
- `.softfield/project.md`, "Ornament never looks like a status" under it: "ticks, stripes, grid and plate headers" becomes "ticks, stripes and plate headers".
- `.softfield/cards/f81-assess-the-current-ui-state-of.md` D3: replace its last sentence ("The faint 32 px grid on the floor is `--grid`.") with "F215 removed the grid from the floor." Leave the rest of the doc as it is: it records what was built.

If one of these already reads that way, leave it and do the others.

### Done when
- `.softfield/project.md` has the two wordings above, each once, and nothing else in it changes
- F81's D3 says F215 removed the grid from the floor
- no test is added: this is wording, and no test reads the live `.softfield/project.md` (F388); `tests/factory_dashboard/test_dashboard.py` still passes
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
said: I changed nothing: the ticket can't be done as written. It tells me to edit the "Factory theme" preference in runner/instructions/author/owner.md, but that rule now lives in .softfield/project.md (line 16, and "Ornament never looks like a status" on line 18). The author's file has no mention of a grid, and project.md is not among this ticket's files. This is already planned:…
```
