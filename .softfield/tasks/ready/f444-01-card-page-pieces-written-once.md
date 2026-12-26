---
id: f444-01-card-page-pieces-written-once
milestone: f444-clean-ups-from-reviews-11
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/templates/milestone.html
tests:
  - tests/factory_dashboard/test_card.py
---

### Goal
On a card's page, the list of its stages and the three savings figures are each written once, for a card with a review and one without.

### Context
D1 in `.softfield/cards/f444-clean-ups-from-reviews-11.md`. All the work is in `factory_dashboard/templates/milestone.html`.
- Follow `code_row` in that file: a macro both kinds of card already call.
- The stages list is the whole `<ol class="grew">`, written in the section and in the fold with `id="grew"`.
- The savings figures are the three `<div class="stat">` that read `milestone.savings`, written in the section with `id="savings"` and in the "What it cost" fold.
- Define both macros above the first `{% if not sheet %}` that uses them, outside any `if`, so both branches see them.
- **Only the repeated part moves.** What is around it differs and stays with each caller: the section or the fold, the heading, the line under the list, the conditions, and the `stats money` box, which carries `id="savings"` in the fold only.
- `factory_dashboard/templates/project.html` has savings figures with other words: leave it.

### Done when
- `<ol class="grew">` is written once in the template, and so is "what Claude would have spent writing the"
- a card without a review and a card with one show the same stages, dates, current stage and savings figures as before, with the same ids and classes
- `id="savings"` is still on the page once at most
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
