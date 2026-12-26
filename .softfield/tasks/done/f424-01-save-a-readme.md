---
id: f424-01-save-a-readme
milestone: f424-allow-reading-and-editing-a-project
difficulty: 4
depends_on: []
files:
  - runner/memory.py
  - runner/requests.py
tests:
  - tests/runner/test_memory.py
  - tests/runner/test_requests.py
  - tests/runner/test_cli.py
agent: lead
area: factory
---

## Goal
A `save_memory` request can write a project's root `README.md`, committed on its main as the owner wrote it, and no test of Softfield reads Softfield's README any more.

## Context
- Read `.softfield/cards/f424-allow-reading-and-editing-a-project.md`, "What the code does today" and Decisions D1, D3 and D4. **The owner wants nothing that automatically checks what they write in a README: add no check, warning or setting for its content.**
- `editable`, `file_name`, `held` and `save` are in `runner/memory.py`; `_save_memory` and `_write_memory` in `runner/requests.py`. Both of those take `path.parents[1]` for the project's folder, which is right for `.softfield/project.md` only: a root README's folder is its parent.
- The tests to take out are in `tests/runner/test_cli.py`: `test_the_readme_names_real_commands_and_the_everyday_ones` with its helper `_readme_commands`, `test_the_readme_installs_from_this_repo_in_three_commands`, and the last three lines of `test_the_docs_link_real_files_and_the_readme_links_what_softfield_is`, which read the README. The rest of that last test guards the pages of `docs/` and stays, under a name that no longer mentions the README.
- New tests build their own repo in a temporary folder and never read this repo's README.

## Done when
- `memory.editable("<project>/README.md", conn)` gives the registered project's root README and None; any other file name after the `/`, or an unknown or forgotten project, raises `Refused`.
- `memory.file_name("<project>/README.md")` is `README.md`, so a refused save's words are named "Your edit of README.md" on the desk.
- A `save_memory` with that subject writes the text and commits it alone on the project's main with the message `Memory: save README.md`, whatever the text says: a made-up command or a broken link is saved.
- A README that isn't there yet is created when `base` is the fingerprint of an empty text. If the commit fails, the old file is back as it was, and a new one is gone.
- A README that is a link is refused, in words that name `README.md`. A save asked on another project's requests is refused too.
- `memory.held` holds a README only for an open save of the same README: an open Remember for the project's rules, or an open save of its `.softfield/project.md`, doesn't.
- Saves of `.softfield/project.md` and of the owner's own files work as before.
- No test in `tests/` reads this repo's root `README.md`; the check of the links in `docs/` and `runner/instructions/` still runs.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
