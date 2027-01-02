---
id: f335-05-pictures-on-the-memory-page
milestone: f335-improve-what-the-what-makes-softfield
agent: lead
difficulty: 4
depends_on: []
files:
  - factory_dashboard/memory.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
The Memory page's Formatted view of a project's `README.md` draws the pictures that are files in that project.

### Context
- The picture to build is Proposed in `.softfield/cards/f335-mockup/memory-pictures.html`; D13 in `.softfield/cards/f335-improve-what-the-what-makes-softfield.md` is the rule.
- `_IMAGE`, `def _no_images`, `def _blocks` and `def formatted_html` in `factory_dashboard/memory.py`: every image is its words in italics today, whether typed as Markdown or as an `<img>` tag. Text is escaped by `inline_html` around private marks: keep that order.
- The example of serving a picture from a project's folder: `def milestone_shot` in `factory_dashboard/card.py`. The project picked is `?project=`, which a picture's address must carry.
- **The dashboard has no password: the new address serves a file only when that project's README names it as a picture.**

### Done when
- a png, jpg, jpeg, gif or webp file of the project, named by its README in Markdown or in an `<img>` tag, is drawn with its words as `alt`; `./docs/a.png` and `/docs/a.png` mean the same as `docs/a.png`
- it is drawn whole within the reading box, on a phone and on a computer, checked by its measured size on the page, and a tap opens it full size in a new tab
- a picture on another site, an svg, a missing file, and a path that leaves the project's folder (`..`, or a link anywhere on the way) stay as their words in italics, and the page asks no other site for anything
- the address answers 404 for a file the README doesn't name, one of another project, each case of the line above, and a project with no README
- a picture inside a code span or a code block stays as typed; Raw is unchanged; every other file on the page still shows a picture as its words
- a picture's words and path are escaped: a quote or a `<` in either makes no tag
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
