---
id: f424-03-formatted-draws-code-and-tables
milestone: f424-allow-reading-and-editing-a-project
difficulty: 3
depends_on: []
files:
  - factory_dashboard/memory.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_memory.py
area: factory
---

## Goal
On the Memory page, Formatted draws code blocks and tables, and joins the typed lines of one paragraph, so any file there reads as it was meant to.

## Context
- Read `.softfield/cards/f424-allow-reading-and-editing-a-project.md`, Decision D7. The picture: the open README of `.softfield/cards/f424-mockup/readme.html` (Proposed).
- The code: `_blocks` and `formatted_html` in `factory_dashboard/memory.py`. It hands plain lines to `_to_html` in `factory_dashboard/markup.py`, which other pages use: leave that one as it is.
- `formatted_html` cuts the text at the "## Remembered" heading and at the next "## " heading before `_blocks` runs: neither may be found inside a code block.
- Table cells are drawn with `inline_html`. A test helper, `_files` in `tests/factory_dashboard/test_memory.py`, reads Formatted up to the first closing div: draw no div inside it.
- **Everything in the file stays escaped, in code blocks and cells too.**

## Done when
- Lines between two ``` fences (a language after the first is allowed) are one code block, as typed: a `# comment`, a `- dash`, a `> quote` or `**stars**` inside isn't formatted. A fence never closed runs to the end of the text.
- A row of cells followed by a `|---|---|` row is a table with that first row as its header, up to the first line that isn't a row; bold, code and links work in cells, and a `|` line with no such row under it stays text.
- Typed lines that follow each other are one paragraph, joined with a space; an empty line, a heading, a quote, a list, a table or a fence ends it. Lists, their wrapped lines and quotes are drawn as before.
- An image is drawn as its words, in italics, with no picture loaded and no link to it.
- On a phone (390 px) a wide table or a long command scrolls sideways inside itself, and the page doesn't.
- A script tag in a code block or a cell shows as text.
- The "## Remembered" section keeps its colour and links.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 4987
gate_failures: ['lint']
tokens: 5091232
```
