---
id: f443-01-repoint-two-stale-tickets
milestone: f443-two-waiting-tickets-f215-02-and
agent: lead
difficulty: 2
depends_on: []
files:
  - .softfield/tasks/ready/f215-02-theme-rule-without-grid.md
  - .softfield/tasks/ready/f37-01-names-beside-numbers.md
  - .softfield/cards/f215-i-m-not-a-fan-of.md
  - .softfield/cards/f37-in-planning-mode-it-tends-to.md
  - .softfield/project.md
  - runner/instructions/author/owner.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
f215-02 and f37-01 change the rules in `.softfield/project.md`, which every Softfield job reads, and no longer the author's default file, which the owner's own file replaces.

### Context
Read D1–D4 in `.softfield/cards/f443-two-waiting-tickets-f215-02-and.md`: they hold the exact wording. First look at which folder of `.softfield/tasks/` each ticket is in: they may have run before this one.
- **In `ready/`:** rewrite the ticket under the same id, as D1 (f215-02) or D2 (f37-01) says. Don't do its work here: `.softfield/project.md` and `runner/instructions/author/owner.md` stay untouched for it.
- **In `done/`:** leave the ticket alone and put right what it left, as D3 says.
- **In `blocked/` or `later/`:** change nothing for it but its card's doc: its own card's thread brings it back.
- In all three cases, correct its card's doc as D4 says.

### Done when
- a ticket still in `ready/` names `.softfield/project.md` in its `files:`, Context and Done when, nowhere names `runner/instructions/author/owner.md`, and passes `softfield check-tickets`
- for a ticket already in `done/`, `.softfield/project.md` holds its rule as D1 or D2 words it, once, and `runner/instructions/author/owner.md` doesn't hold it
- the docs of F215 and F37 name `.softfield/project.md` as the rule's file
- no test is added: this is wording; the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)
