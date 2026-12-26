# Milestone F354: Idea plate: its inline scripts move to one static idea.js

> **State:** done · **Area:** factory · **Origin:** review · **From:** F341 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f354-simpler-factory-dashboard-templates-partials-idea-3-start`. Report: [`.softfield/reviews/f354-simpler-factory-dashboard-templates-partials-idea-3.md`](../reviews/f354-simpler-factory-dashboard-templates-partials-idea-3.md).
> Planted by the owner on 2026-12-05.

## Notes
Simpler: factory_dashboard/templates/_partials/idea.html carries three long inline scripts (the Plant buttons' config-request, Edit first and Put them back); move them into one small static idea.js with named functions, so the template drops about 6 dense lines and the behaviour gets one place to read. From F341's review.

## Expected outcome
Nothing you'll see: idea plates on a card's thread and its milestone page behave exactly as today (Edit first, your words, Put them back, the greyed Plant buttons on an empty box, "On its way" at the press). The plate's template calls named functions from one new file, `factory_dashboard/static/idea.js`, instead of carrying the code inline.

## Done when
- `_partials/idea.html` holds no inline script body: each of its five handlers is one call to a named function in `idea.js`.
- `tests/factory_dashboard/test_thread.py`'s idea-plate tests pass unchanged.

## Decisions
- **D1. All five handlers move, not three.** Besides the three the note names (the Plant buttons' `hx-on::config-request`, Edit first's `onclick`, Put them back's `onclick`), the plate carries two more: the box's `oninput` (greys out the Plant buttons when empty) and the Plant buttons' `hx-on::before-request` (turns the plate "on its way"). Leaving those two inline would keep half the behaviour in the template, so they move too.
- **D2. Named global functions, called from short attributes.** `idea.js` defines five plain functions, each taking the element (and the htmx event where needed), e.g. `ideaEdit(button)`, `ideaPutBack(button)`, `ideaWordsChanged(box)`, `ideaSendWords(button, event)`, `ideaOnItsWay(button)`. The template keeps one short call per attribute (`onclick="ideaEdit(this)"`, `hx-on::config-request="ideaSendWords(this, event)"`), so reading the template still says which button does what, and plates swapped in later by htmx need no re-binding. Not event delegation: it would hide which element has behaviour.
- **D3. Loaded once, from `base.html`,** with `defer`, beside `charts.js` and `notify.js`. The plate shows on the thread (`thread.html`) and the milestone page (`milestone.html`), and soon on the report page (f59-04) and the memory plate (f180-04, which copies this partial's shape): loading it from the base serves all of them without each page remembering to. The file is a few hundred bytes.
- **D4. Same behaviour, word for word.** The function bodies are today's inline code, made readable (one statement per line, a one-line comment each naming F302/F327 where the rule comes from). No logic changes, so no new test and no mock-up: the existing plate tests in `tests/factory_dashboard/test_thread.py` (Edit first, changed words sent, emptied box, Put them back, sent words) are the check.
- **Builds on** `_partials/idea.html` and `base.html`'s script list; adds one static file and makes nothing removable.

## Tickets
- f354-01-idea-plate-script-in-idea-js (developer)
