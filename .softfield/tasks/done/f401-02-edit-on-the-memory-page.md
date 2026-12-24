---
id: f401-02-edit-on-the-memory-page
milestone: f401-the-memory-page-could-let-me
difficulty: 4
depends_on:
  - f401-01-save-memory-request
files:
  - factory_dashboard/memory.py
  - factory_dashboard/templates/memory.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_memory.py
area: factory
---

## Goal
On the Memory page, each file the owner may change has an Edit button that opens its raw text in a box with Save and Cancel; Save sends a `save_memory` request, and the file shows it on its way, held, or refused with the owner's text kept.

## Context
- The picture to build: `.softfield/cards/f401-mockup/edit-in-place.html` (Proposed).
- Read `.softfield/cards/f401-the-memory-page-could-let-me.md`, Decisions D1 and D4–D6.
- The page: `memory_page`, `parts` and `whose` in `factory_dashboard/memory.py`; `factory_dashboard/templates/memory.html`; `.mem-file` in `factory_dashboard/static/dashboard.css`.
- The request, from f401-01: kind `save_memory`, subject the file's key (`you`, `engineering`, `known-range`, or the project's name), value JSON `{"text", "base"}` with `base` from `memory.fingerprint`; posted to the factory's project for your own files and to the project for its own rules file, the way `memory_vals` in `factory_dashboard/card.py` picks it. `memory.held(conn, key)` says why Save must wait. A request's state: its latest row in `owner_requests` (as `memory.state` reads a `remember`'s).
- The buttons and the box follow the memory plate's Edit (`factory_dashboard/templates/_partials/memory_line.html`), which posts to `/requests` with `hx-vals`.
- The dashed on-its-way edge: `.way-row` in `dashboard.css`; a new colour joins the tokens at its top first.

## Done when
- Your own owner, engineering and known-range files and the picked project's `.softfield/project.md` have Edit beside "Read it"; the files shipped with Softfield, a project's `.softfield/developer.md` and `AGENTS.md` have none.
- Edit opens the raw text in a monospace box with Save and Cancel (44 px high at least); Save is off until the text changes and when it is empty; Cancel closes it with nothing sent.
- Save posts `save_memory` with the text and the fingerprint of the text the page drew, and at once, without a reload, the file shows the new text with the dashed edge and "Saving at the runner's next pick", and no box; a reload while it is open shows the same.
- While `memory.held` gives a reason, Edit is off and the reason shows under it.
- A refused save shows "Not saved: <the result>" on its file with the box open holding the refused text, and Save sends it against the file as it is now.
- The path line reads "This file is yours: press Edit, or change it in any editor (<path>). The next job reads it as it is."; a project's `.softfield/project.md` says "Saved on <project>'s main"; the lede reads as in the mock-up.
- It looks as in the mock-up on a phone (390 px) and on a wide screen, dark and light.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6216
gate_failures: ['stopped', 'protected-paths']
tokens: 5826473
```
