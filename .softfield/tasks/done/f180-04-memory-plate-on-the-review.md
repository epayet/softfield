---
id: f180-04-memory-plate-on-the-review
milestone: f180-how-does-one-mould-their-taste
difficulty: 4
depends_on: [f180-01-memory-lines-and-keep]
files:
  - factory_dashboard/milestones.py
  - factory_dashboard/templates/_partials/memory_line.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
On a review's sign-off sheet, a memory line in "How the work went" is drawn as a memory plate with Keep and Drop, never as a Plant idea.

### Context
The picture to build is the Proposed of `.softfield/cards/f180-mockup/memory.html` (the review sheet at its end, and the plates under "Waiting for you"). Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D4 and D6.
- Copy the shape of `factory_dashboard/templates/_partials/idea.html` and `idea_plate` and `idea_vals` in `factory_dashboard/milestones.py`. Each button posts a `remember` request through `/requests`: `subject` the suggestion's id, and `value` JSON with `keep` true or false plus the line's `verb`, `scope`, `text` and `old`. Post it to the factory's project for `everywhere` (`_factory_project`), else to the named project.
- Parse with f180-01's memory module (runner/memory.py) and read each plate's state from it. Don't parse the line again in the dashboard.
- `review_ideas` must skip memory lines. `_to_html` draws the sheet: a memory line becomes the plate where the quote stood.
- Add the `--memory` token to both themes' `:root` in `factory_dashboard/static/dashboard.css`, then `.idea.memory` uses it for its edge. The tag says the verb, the scope and the file (`Remember · everywhere · owner.md`). A Change shows its old line struck through above the new one.

### Done when
- a sheet whose lessons hold `> Remember (everywhere): Keep a replan ticket after any chain of moves.` shows one memory plate with Keep and Drop, and no Plant idea for it
- Keep's `hx-vals` parse as JSON with kind `remember`, the line's id, `keep: true` and the factory's project; Drop's has `keep: false`
- pressing either shows the plate on its way at once (dashed), as an idea does
- a kept, dropped or refused line shows its state and the runner's words, without buttons
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 4080
gate_failures: ['stopped', 'protected-paths']
tokens: 8193151
```
