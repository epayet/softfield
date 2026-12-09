---
id: f180-14-memory-plate-buttons-reach-the-runner
milestone: f180-how-does-one-mould-their-taste
difficulty: 3
depends_on: []
finding: f180-cp1-1
area: factory
files:
  - factory_dashboard/milestones.py
  - factory_dashboard/templates/_partials/memory_line.html
  - factory_dashboard/static/idea.js
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
A memory plate's Keep and Drop reach the runner for every scope, and pressing one turns the plate "on its way" with its buttons gone, as an idea's plate does.

### Context
Facts from the checkpoint on f180-04:
- The scopes are `you`, `engineering` (the owner's own files, `memory.is_own` in `runner/memory.py`) or a project's name (ADR 59 item 2). There is no `everywhere` scope: `memory.target` refuses it.
- `memory_vals` in `factory_dashboard/milestones.py` posts to the factory's project only for `everywhere`, else to a project named after the scope. For `you` or `engineering`, `/requests` (`factory_dashboard/requests.py`) answers 404 "no such project" and nothing is asked. Post an own scope to the factory's project (`_factory_project`); a project scope stays as it is.
- `_memory_file` maps a scope to its file: use `memory.OWN_FILES` for the own scopes, the project's file otherwise, with no `everywhere` case.
- The buttons call `ideaOnItsWay` in `factory_dashboard/static/idea.js`, which sets `readOnly` on the plate's `textarea` and removes `.lead-words`; a memory plate has neither, so the call throws before `.actions` is removed and both buttons stay pressable. Make the press work on a memory plate without changing what it does on an idea's.
- The existing tests use `Remember (everywhere)` and call `_to_html` directly. Change them to `you` and `engineering` lines, and add one that reads the review's real page (`/milestones/<key>`, as the other tests in `tests/factory_dashboard/test_milestones.py` do) and finds the plate in "How the work went".

### Done when
- on a review page, a `> Remember (you): …` plate's Keep posts kind `remember` to the factory's project, and the tag reads `Remember · you · owner.md`; an `engineering` line reads `engineering.md`
- a `> Remember (travel-companion): …` plate posts to `travel-companion` and its tag names project.md
- `ideaOnItsWay` on a memory plate leaves no `.actions` in it and shows its `.way` line (a test reads `factory_dashboard/static/idea.js` and checks it guards the textarea and lead words, or a browser test if one exists)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 980
gate_failures: []
tokens: 1227803
```
