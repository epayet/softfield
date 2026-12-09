---
id: f180-01-memory-lines-and-keep
milestone: f180-how-does-one-mould-their-taste
difficulty: 6
depends_on: [f180-11-preferences-apart-from-craft]
agent: lead
files:
  - runner/memory.py
  - runner/requests.py
  - tests/runner/test_memory.py
  - tests/runner/test_requests.py
tests:
  - tests/runner/test_memory.py
  - tests/runner/test_requests.py
---

### Goal
The runner reads memory suggestions (Remember, Forget, Change), and applies a `remember` request: Keep writes the line into `owner.md` or a project's `project.md` and commits it, Drop only records it.

### Context
Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D1 to D4, and `.softfield/adr/59-the-factory-remembers-what-you-approve.md` items 2 and 3. Write the tests first: `runner/` is protected.
- The new module is `runner/memory.py`. It parses the line form (D1), picks the file for a scope (D2), applies a suggestion to a file's text (D3) and gives a suggestion's state from the `owner_requests` rows (D4). Keep it free of the dashboard: `factory_dashboard/` will import it.
- The request follows `PLANT` in `runner/requests.py`: a constant beside it, a branch in `_apply`, and a commit of the one file alone, as `_plant` commits its card.
- `you` and `engineering` always write the owner's own file: the path `config.author_override` in `runner/config.py` gives for owner.md or engineering.md. When that file doesn't exist, first copy the package's default from `runner/instructions/author/` there (engineering.md is created there by f180-11), then apply. Never write the package's copy (ADR 59 item 1). When the machine folder is a git repo, commit that one file there as `Memory: <verb> <id>`; otherwise commit nothing.
- Matching for Forget and Change ignores surrounding whitespace and a leading `- `, and needs exactly one line.

### Done when
- every line form in D1 parses, with its scope, its text and, for Change, both sides of the `→`; a quoted line that isn't one of the three is no suggestion, and Plant ideas never parse as one
- Keep on a Remember appends `- <text> (owner, <date>, from <source>)` under `## Remembered`, adding the heading once at the end when it's missing; a project's file is committed alone as `Memory: remember <id>`
- Keep on a `you` or `engineering` line with no file of the owner's yet creates it from the package's default, then applies the line; the package's copy is unchanged (tests point the machine folder at `tmp_path`)
- with the machine folder a git repo, the kept line is committed there alone; without one, nothing is committed
- Keep on a Forget removes its one line, and Keep on a Change replaces it; with no matching line or several, the file is unchanged and the request's result says which ("no line starts with …", "2 lines start with …")
- Drop changes no file, and its result is `dropped`
- a scope that names a project not registered is refused with its name
- a suggestion with no request is waiting; with an open one it is on its way; with a finished one it is kept, dropped or refused, with the result's words
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
