---
id: f180-19-edit-before-you-keep
milestone: f180-how-does-one-mould-their-taste
difficulty: 4
depends_on: [f180-18-the-button-is-the-verb]
files:
  - factory_dashboard/templates/_partials/memory_line.html
  - factory_dashboard/static/idea.js
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
A Remember or Change plate has an Edit button. It opens the line's words in a box, and the owner can change them, then send "Remember this" or "Change to this", or Cancel.

### Context
The picture is the second plate in the Proposed of `.softfield/cards/f180-mockup/suggestion-actions.html`. Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D15.
- The plate is `factory_dashboard/templates/_partials/memory_line.html`. Its main button posts `vals_keep`, a JSON whose `value` holds `verb`, `scope`, `text` and `old` (`memory_vals` in `factory_dashboard/milestones.py`). An edit sends the same request with the box's words as `text`. The runner applies the value's words (`from_request` in `runner/memory.py`), so nothing changes there.
- Build the sent value in the browser as `#start-form` does in `factory_dashboard/templates/projects.html`: `htmx:configRequest` puts the box's words into `value`. The worked example is in `.softfield/developer.md`, "A form whose fields go to the runner as one JSON request". Its script goes in `factory_dashboard/static/idea.js`, beside `ideaOnItsWay`, which the sent button calls too.
- A Forget plate has no Edit. A box that is empty, or only spaces, can't be sent.
- Colours from the tokens only: the box's edge is `--memory`.

### Done when
- a Remember plate and a Change plate each show Edit; a Forget plate doesn't
- Edit shows a box holding the line's words (for a Change, its new line) with "Remember this" or "Change to this", and Cancel, which closes it and leaves the plate as it was
- sending posts kind `remember`, the same subject, and a value whose `text` is the box's words, with `verb`, `scope` and `old` unchanged; the plate shows on its way at once (a browser test reads the posted request from the database)
- an empty box sends nothing
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: all-tests)
attempts: 3
tokens: 16716462
logs: .softfield/var/runs/20261211-010851/f180-19-edit-before-you-keep
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
