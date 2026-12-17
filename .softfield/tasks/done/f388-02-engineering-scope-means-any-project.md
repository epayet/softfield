---
id: f388-02-engineering-scope-means-any-project
milestone: f388-lead-suggestion-keeping-backfill-lines-on
difficulty: 2
agent: lead
depends_on: []
files:
  - runner/prompts.py
  - runner/instructions/lead.md
tests:
  - tests/runner/test_prompts.py
area: factory
---

## Goal
Every brief that asks for a memory suggestion says what each scope means in the same words, written once, and `engineering` says what ADR 59 item 1 means: taste true of any code, never a rule about one project's files, pages or tools.

## Context
- ADR 59 item 1 (`.softfield/adr/59-the-factory-remembers-what-you-approve.md`) defines the engineering file as "how you like software built, true of any code and nothing to do with Softfield". The briefs shorten it to "`engineering` (how code should be built)", which lost that half. On F388's thread the planner then suggested `> Remember (engineering): A test never reads a file the owner changes from the dashboard (project.md, the board order, cards)…`, a Softfield rule, and the owner caught it.
- The same scope words are written three times: the review brief in `runner/prompts.py` (section "8. How the work went", "The scope is `you` (how to work with the owner), `engineering` (how code should be built) or this project's name…"), the planner brief in `runner/prompts.py` (the `remember` outcome, "the scope being `you` (…), `engineering` (…) or the project's name…"), and item 8 of the review section in `runner/instructions/lead.md`. `tests/runner/test_prompts.py` asserts `"`engineering` (how code should be built"` in one brief.
- The weekly report brief in `runner/prompts.py` ("`<scope>` is one of the files below") names files rather than meanings; leave it as it is.

## Done when
- One module-level string in `runner/prompts.py` holds the three scopes' meanings, and both the review brief and the planner brief use it (no copy of the words in either). `engineering` reads in substance: "taste in how code is built, true in any project; a rule that names this project's files, pages or tools goes under the project's name".
- `runner/instructions/lead.md` item 8 says the same meaning for `engineering`; a test asserts that the string's `engineering` words appear in lead.md, so the copies can't drift.
- The existing assertion in `tests/runner/test_prompts.py` is updated to the new words, and a test checks that both briefs contain the one string.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
