---
id: f65-08-round-text-and-answers
milestone: f65-what-happens-if-i-comment-on
difficulty: 3
depends_on: [f65-03-round-on-page]
files:
  - factory_dashboard/sheet.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_sheet.py
finding: f65-what-happens-if-i-comment-on-C1-1
---

### Goal
On a card's page after a review round, the round's text reads as formatted text, and "Needs your answer" is in sight without opening "The whole card, as it is now".

### Context
Read `_review` and `class Review` in `factory_dashboard/sheet.py`, the `#review` section of `factory_dashboard/templates/thread.html`, and the three F65 D3 tests at the end of `tests/factory_dashboard/test_sheet.py`. The picture is `.softfield/cards/f65-mockup/round.html`.

What f65-03 left wrong:
- `round_text` is the lead's raw Markdown, printed with `| safe`: a list shows as "- Changed.", `**bold**` keeps its stars, and HTML in it isn't escaped. The sheet's other sections go through `_to_html` (`factory_dashboard/markup.py`), which formats and escapes.
- "Needs your answer" (`review.decisions`) sits inside the closed "The whole card, as it is now" fold. f65-03 asked for it outside, since it needs an answer.
- The quotes have no style: the browser's own `blockquote` margin takes 40 px on each side of a phone, and a message of several lines runs into one. `asked`'s text holds line breaks (a message, then "On your point 2: …").
- The quotes' time reads "Oct 09 08:12"; the rest of the page writes "09 Oct 08:12" (`"%d %b %H:%M"`).

The tests passed with all of this because they look for words anywhere in the section. Assert where a thing is and how it is drawn.

### Done when
- a `round` of `"- **Sign off** says what it does.\n- Use <b>."` shows as a list of two items, "Sign off" in bold, and `<b>` as text
- with a `round` and a `decisions` that asks something, "Needs your answer" is open, after the round's text and before the closed "The whole card, as it is now" fold; a browser test sees it with `is_visible()` while In short, inside the fold, is not visible until the fold is opened
- Sign off and "The whole review ›" stay outside the fold
- each quoted message shows its local time as "09 Oct 08:12", and keeps its line breaks
- at 390 px, a round with a quoted message holding one very long word doesn't scroll sideways
- the round's heading and the quotes' left edge follow the picture, in the tokens at the top of `factory_dashboard/static/dashboard.css`, under `.thread-page #review`
- without a `round`, the section is unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2207
gate_failures: []
tokens: 4396690
```
