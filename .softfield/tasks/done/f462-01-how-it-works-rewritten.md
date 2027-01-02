---
id: f462-01-how-it-works-rewritten
milestone: f462-bring-docs-how-it-works-md
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - docs/how-it-works.md
  - docs/workflow.md
tests:
  - tests/runner/test_cli.py
---

### Goal
`docs/how-it-works.md` becomes the short, current overview the owner approved, and `docs/workflow.md` says the board's order decides which ticket is next.

### Context
- The words: "Draft of the page" in `.softfield/cards/f462-bring-docs-how-it-works-md.md`. The quoted block there is the whole new file: copy it without the leading `> ` of each line, and change no word. Nothing of the old page stays.
- In `docs/workflow.md`, only step 1 of "Per-task loop" changes. It becomes: "Pick the first ticket of `.softfield/tasks/ready/`, in the board's order (`.softfield/order.txt`), whose `depends_on` are all in `done/`."
- `tests/runner/test_cli.py` already checks the links of every page in `docs/`: no test needs a change, and none may read the page's words.

### Done when
- `docs/how-it-works.md` is the draft, word for word, with its diagram in a `mermaid` block and no line starting with `>`
- `docs/workflow.md` differs from main in that one step only
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 704
gate_failures: []
tokens: 340962
```
