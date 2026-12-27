---
id: f455-02-comment-boxes-shown-by-one-rule
milestone: f455-clean-ups-from-reviews-13
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
  - factory_dashboard/templates/proposal.html
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
On a proposal's review page, the stylesheet alone lays out an open comment box; the page's script only opens and closes it.

### Context
D2 in `.softfield/cards/f455-clean-ups-from-reviews-13.md`.
- In `factory_dashboard/static/dashboard.css`, the rule `.proposal-page .comment-box` gets `display: flex`, and loses its comment "shown as flex by the page's script".
- A closed box stays closed: `[hidden] { display: none !important; }`, further down that file, already wins over it.
- In `factory_dashboard/templates/proposal.html`, the last inline script sets `box.style.display` on five lines, each right after a line that sets `box.hidden`. Remove the five; **keep every `box.hidden` line**.
- `factory_dashboard/templates/thread.html` has a `comment-box` of its own, a fold under `.thread-page`: leave it.
- For the new test, use `_kinds_page` and `_style` in `tests/factory_dashboard/test_proposal.py`, as `test_information_has_the_box_button_and_comment_box_of_the_others` does.

### Done when
- `style.display` is nowhere in `factory_dashboard/templates/proposal.html`
- a new browser test opens each of the three boxes (a point's Comment…, a choice's "Anything to add?" by pressing another option, and Note…): each is visible and its computed `display` is `flex`; closed again the same way (the lead's pick, for the choice), each is not visible (it passes on main too)
- a comment and a note that waited in the tab still open their boxes after a reload
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
