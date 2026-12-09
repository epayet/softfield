---
id: f180-16-briefs-name-the-real-scopes
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: []
finding: f180-cp1-3
agent: lead
area: factory
files:
  - runner/prompts.py
  - runner/instructions/lead.md
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
The review's and the planner's briefs, and `lead.md`'s sign-off sheet, ask for memory lines with the scopes the runner takes: `you`, `engineering` or a project's name.

### Context
Read `.softfield/adr/59-the-factory-remembers-what-you-approve.md` items 1 and 2.
- `runner/prompts.py` (the review brief's "How the work went", and the planner reply's `remember` outcome) and `runner/instructions/lead.md` (Sign-off sheet, item 8) still write `> Remember (everywhere): …`. `memory.target` in `runner/memory.py` refuses `everywhere` ("no project named everywhere is registered"), so every such Keep is refused.
- f180-11 split the owner's file into owner.md (`you`) and engineering.md (`engineering`): say which goes where in one plain clause each.

### Done when
- no brief and no line of `runner/instructions/lead.md` offers `everywhere` as a memory scope; `tests/runner/test_prompts.py` checks the review and planner briefs name `you` and `engineering`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
