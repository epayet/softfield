---
id: f436-02-compare-two-lines
milestone: f436-a-memory-change-suggestion-strikes-only
area: factory
difficulty: 3
depends_on: []
files:
  - factory_dashboard/compare.py
  - tests/factory_dashboard/test_compare.py
tests:
  - tests/factory_dashboard/test_compare.py
---

### Goal
Add a function that compares an old and a new line word by word and returns both as HTML, the words that go in `<del>` and the words that are new in `<ins>`.

### Context
D3 in `.softfield/cards/f436-a-memory-change-suggestion-strikes-only.md`. The picture is `.softfield/cards/f436-mockup/now-and-new.html` (Proposed). Nothing calls the function yet: f436-03 does.
- The new module `factory_dashboard/compare.py` holds `compare(old: str, new: str) -> tuple[Markup, Markup]`: a plain function, no database, no template.
- Take `**` and backticks out of both lines first, then split on whitespace. Compare the two lists of words with `difflib.SequenceMatcher` from the standard library, `autojunk=False`.
- One pair of tags goes round each run of changed words, not round each word. Words are joined by single spaces.
- Fewer than four unchanged words between two changes count as changed on both sides, so the marks don't come out as confetti. Unchanged words at the start or the end of the line always stay unmarked.
- When the matcher's `ratio()` is under 0.5 the line is a rewrite: the whole old line is one `<del>` and the whole new line one `<ins>`.
- **Escape every word** (`markupsafe.escape`): the lines hold `<`, `&` and quotes.

### Done when
- `a b c d e f` against `a b c d x f` gives `a b c d <del>e</del> f` and `a b c d <ins>x</ins> f`
- words only added give an old line with no `<del>`; words only removed give a new line with no `<ins>`
- two changes with three unchanged words between them make one run on each side; with four between them, two runs
- two lines with little in common are wholly struck and wholly new
- `**bold**` and `` `code` `` lose their marks, and a line that differs only in them has no `<del>` or `<ins>`
- `<script>` in either line comes out escaped
- with the tags taken out, each result reads as its line's words
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 4611
gate_failures: ['lint']
tokens: 2481962
```
