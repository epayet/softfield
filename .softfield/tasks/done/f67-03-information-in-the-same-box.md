---
id: f67-03-information-in-the-same-box
milestone: f67-in-proposals-sometimes-i-see-d1
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
On a proposal's review page, an information point has the same box, Comment… button and comment box as every other point, with a grey edge.

### Context
- Decision D7 in `.softfield/cards/f67-in-proposals-sometimes-i-see-d1.md`; the picture is `.softfield/cards/f67-mockup/same-boxes.html` (Proposed).
- `factory_dashboard/templates/proposal.html`: the `.kinds-key` line, and in `#key-points` the `.tags` row and the `.change-btn`, which is `link` for `info` and `btn plain` for the rest. The `.tags` row is the pattern to follow: `info` joins it with "For your information".
- `factory_dashboard/static/dashboard.css`, the "F67 D2" block: `.key-point.info` drops the box and has its own text colour and a wide-screen rule. Those rules and `.change-btn.link` go; `info` gets an edge written like `.key-point.attention`'s, in `--muted`. Update the block's comment.
- Comment boxes: `textarea.comment` is 14 px with 8 px padding, by a rule shared with the thread page; `.choice-words` is 16 px. On the review page only, give both one rule. Leave the thread page as it is.
- `test_key_points_show_by_kind_information_first` in `tests/factory_dashboard/test_proposal.py` pins the old look (no edge, muted text, no tag, "plain line"). Change those assertions to the new look and keep its others.

### Done when
- An information point has the same background, padding and text colour as a "Needs a look" point, a 6 px `--muted` left edge, and the tag "For your information".
- The line above the points says "grey edge: for your information".
- Its Comment… button has the same computed font, colour, border and height as a "Needs a look" point's.
- On the review page, the comment box of an information point, of a "Needs a look" point and of a choice have the same computed font size (16 px), padding and border.
- At 390 px, stepping from an information point to a "Needs a look" point keeps the box's left edge and width, and `layout_problems` finds nothing.
- A proposal whose points have no kind keeps its boxes, with no tag and no colour key.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1518
gate_failures: []
tokens: 3140673
```
