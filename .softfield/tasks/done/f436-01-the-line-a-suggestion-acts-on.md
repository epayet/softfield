---
id: f436-01-the-line-a-suggestion-acts-on
milestone: f436-a-memory-change-suggestion-strikes-only
area: factory
difficulty: 3
agent: lead
depends_on: []
files:
  - runner/memory.py
  - tests/runner/test_memory.py
tests:
  - tests/runner/test_memory.py
---

### Goal
Give the dashboard one function that returns the whole line a Change or a Forget acts on, found by the same rule the runner applies, and let that rule find a line whose bold or code marks the suggestion left out.

### Context
D1 and D2 in `.softfield/cards/f436-a-memory-change-suggestion-strikes-only.md`. The code is in `runner/memory.py`.
- `_the_line` finds the one line starting with a suggestion's `old`. `edit` uses it; keep it the only place that decides.
- The new `current_line(conn, suggestion)` returns that line's words as `_key` leaves them (no indent, no bullet). It reads the scope's file through `target`, falling back to the package's default for the owner's own files, as `apply` does with `_text_now`, and raises `Refused` with the reasons `target` and `_the_line` already give.
- The matching: first as written, as today. Only when no line matches, compare again with `**` and backticks taken out of both sides. So a line found today is still the one found.
- The real case: F420's review suggests a Change of `Show what the owner asked for at once`, and the line in project.md opens with that sentence in bold, so keeping it is refused today.
- A test builds its own files under `tmp_path`, with `config.MACHINE_ENV` set as `test_you_and_engineering_write_the_owners_own_files` does. It never reads this repo's project.md.

### Done when
- `current_line` returns the whole line, without its bullet, for a Change and a Forget, from the owner's own file, from the package's default when they have none, and from a registered project's project.md
- it raises `Refused` for an unknown project, for no matching line and for several, with the same words `edit` gives for the last two
- a Change whose `old` has no `**` or backticks replaces a line that has them, and the bullet is kept
- when one line matches as written and another only without its marks, the one as written is used; two lines that match only without their marks are refused as several
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
