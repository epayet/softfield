---
id: f424-02-readme-on-the-memory-page
milestone: f424-allow-reading-and-editing-a-project
difficulty: 4
depends_on:
  - f424-01-save-a-readme
files:
  - factory_dashboard/memory.py
  - factory_dashboard/templates/memory.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_memory.py
area: factory
---

## Goal
The Memory page's "This project" part ends with the project's `README.md`, marked as written for people, to read and edit like the project's rules file.

## Context
- The picture to build: `.softfield/cards/f424-mockup/readme.html` (Proposed); copy its `.mem-people` heading's markup.
- Read `.softfield/cards/f424-allow-reading-and-editing-a-project.md`, Decisions D1, D2, D3, D4 and D6.
- The page: `parts`, `editing` and `memory_page` in `factory_dashboard/memory.py`, and `factory_dashboard/templates/memory.html`. `memory.files` in `runner/memory.py` is protected and lists what jobs are told: don't change it. Build the README's `MemoryFile` in `factory_dashboard/memory.py`.
- Edit, the box, on its way, held and refused are there for the project's rules file: the README uses the same markup, through `editing`, with the request's subject `<project>/README.md`, posted to the project.
- `remote_of` in `runner/push.py` says whether the project has an `origin`.
- The page never judges the README's text: no check, no warning.

## Done when
- The README is the last file of "This project", under the heading "For people · no job is told this". Its facts say "read by people who open the repo", its last change and its word count, with no budget.
- It has Read it (Formatted and Raw) and Edit; Save posts `save_memory` with the subject `<project>/README.md`, the text and its fingerprint. On its way, held and refused look as on the project's rules file.
- While a save of the README is on its way, the project's rules file can still be edited, and the other way round.
- A project with no README shows "No README yet: press Edit to write one", no Read it, and Edit opens an empty box.
- A project whose folder this machine can't read shows no README and no heading for it.
- Under the file: "Saved on <project>'s main.", and only when the project has an `origin`, "It reaches GitHub with the project's next sign-off."
- The picker changes which README shows; the files of the other two parts don't change.
- It looks as in the mock-up on a phone (390 px, nothing scrolls the page sideways) and on a wide screen, dark and light.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 403
gate_failures: []
tokens: 15860
```
