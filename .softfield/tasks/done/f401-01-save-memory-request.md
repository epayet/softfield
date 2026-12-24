---
id: f401-01-save-memory-request
milestone: f401-the-memory-page-could-let-me
difficulty: 5
depends_on: []
files:
  - runner/memory.py
  - runner/requests.py
  - factory_dashboard/requests.py
  - factory_dashboard/queue.py
tests:
  - tests/runner/test_memory.py
  - tests/runner/test_requests.py
agent: lead
area: factory
---

## Goal
The runner takes a `save_memory` request: the owner's whole new text for one of their own memory files or a project's `.softfield/project.md`, written at the next pick unless the file changed after they opened it or something else for that file is on its way.

## Context
- Read `.softfield/cards/f401-the-memory-page-could-let-me.md`, "What the code does today" and Decisions D1–D5 and D7.
- The closest example is the `remember` request: `_remember` and `_commit_alone` in `runner/requests.py`; `target`, `default`, `apply`, `state` and `OWN_FILES` in `runner/memory.py`; `memory_vals` in `factory_dashboard/card.py` for which project a request is posted to.
- A new kind that carries the owner's words joins `owners_words` and `_WORKED` in `runner/requests.py`, the kinds the dashboard accepts in `factory_dashboard/requests.py`, and a `Way` in `factory_dashboard/queue.py` (as `REMEMBER` does there).
- The known-range file is one of your own files (`KNOWN_RANGE` in `runner/memory.py`, `OWN_FILES` in `runner/backup.py`) but not a memory scope; its default is `runner/instructions/author/known-range.md`.
- Tests build their own files in a temporary folder and never read the repo's `.softfield/project.md` or `~/.config/softfield/` (F388 D1).

## Done when
- `memory.fingerprint(text) -> str` (sha256 hex of the text) and `memory.editable(key, conn) -> tuple[Path, Path | None]` exist: `you`, `engineering` and `known-range` give the owner's own file and its package default; a registered project's name gives its `.softfield/project.md` and None; anything else raises `Refused`.
- `memory.held(conn, key) -> str | None` says why a save of that file must wait: an open `remember` request whose scope writes it ("A Remember for this file is on its way"; Forget and Change named by their verb), or an open `save_memory` for it ("A save of this file is on its way"); None when nothing is.
- `save_memory` is a request kind (subject the key, value JSON `{"text", "base"}`) handled at the next pick: a bad value, an empty text, a project file that is a link, or a project not this repo's are refused with a reason; a `base` that doesn't match the file's text now (the default's when the file isn't there) is refused "not saved: <file> changed after you opened it"; otherwise the text is written ending in one newline, committed as `_remember` commits (own files only in a git folder; a project's file alone on its main, restored on a failed commit) with the message `Memory: save <file name>`, and the result is `saved in <path>`.
- A refused `save_memory` carries the owner's words to the desk (`owners_words`), as a refused plant does.
- `save_memory` is listed in the dashboard's accepted kinds and on the Queue page's On its way as "Memory file · <key>".
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
