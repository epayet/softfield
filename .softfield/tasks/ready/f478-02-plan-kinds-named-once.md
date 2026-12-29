---
id: f478-02-plan-kinds-named-once
milestone: f478-clean-ups-from-reviews-19
area: factory
agent: developer
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/proposal.py
  - factory_dashboard/templates/proposal.html
  - tests/factory_dashboard/test_proposal.py
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
The proposal page asks one place which kinds of proposal are approved as a plan, instead of listing them six times.

### Context
D2 in `.softfield/cards/f478-clean-ups-from-reviews-19.md`.
- `runner/planner.py` has both lists already: `NOTED_KINDS` (mockup, plan, replan) and `DRAFTED` (the same and adr). Import them in `factory_dashboard/proposal.py`, beside `KINDS`; don't change `runner/planner.py`.
- `def proposal_review` in `factory_dashboard/proposal.py` passes the page's values to the template. Add two: `notable`, whether `kind` is in `NOTED_KINDS`, and `drafted`, whether it is in `DRAFTED`.
- In `factory_dashboard/templates/proposal.html`, search for `"replan")`: six conditions list the three kinds and use `notable` instead; the one on Reject, which has "adr" too, uses `drafted`.
- The two lines `{% set notable = … %}` and `{% set refresh = … %}` go; what read `refresh` reads `notable`.
- **Keep `kind == "replan"`, `kind == "adr"`, `kind == "merge"` and `kind == "seed"` as they are:** each is about one kind.
- For the new test, `_REVIEW_PLAN`, `_REVIEW_MOCKUP`, `_REVIEW_REPLAN`, `_REVIEW_ADR` and `_REVIEW_MERGE` are proposals ready to use in `tests/factory_dashboard/test_proposal.py`; follow `test_approve_first_is_a_closed_fold_between_approve_plan_and_reject`.

### Done when
- no line of `factory_dashboard/templates/proposal.html` lists several kinds, and `refresh` is no longer set there
- a new test, for each of the five proposals: the page of a plan, a mock-up and a replan has elements with the ids `approve-noted`, `approve-plan`, `approve-first` and `refresh-button`, and the step "Approve with a note: the lead works your comments in"; the page of an ADR and of a merge has none of the five (look for `id="approve-noted"`, not the bare name: the page's script names it on every page)
- the same test: Reject says "the card's plan branch goes" on a plan, a mock-up, a replan and an ADR, and "only this proposal closes" on a merge
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
