---
id: f335-04-short-readme-and-guide
milestone: f335-improve-what-the-what-makes-softfield
agent: lead
difficulty: 4
depends_on: [f335-03-doctor-links-the-phone-steps]
files:
  - README.md
  - docs/guide.md
  - docs/what-softfield-is.md
tests:
  - tests/runner/test_cli.py
---

### Goal
Make `README.md` one short page with "Highlights", and move everything a reader needs later to `docs/guide.md`.

### Context
- The words: "Draft of the README" in `.softfield/cards/f335-improve-what-the-what-makes-softfield.md`, with its Decisions D8 to D12. The owner approved the draft: keep its words, and fix only a fact the code contradicts. The three pictures and their lines stay as `README.md` has them today.
- The sections to move with their words are in D9. From the commands "Install" points at, link back to the README's "Start"; don't write them twice.
- Links change with the move, since the guide is in the same folder as `docs/how-it-works.md`: that one loses its folder, and one to an ADR or to `AGENTS.md` starts one folder up.
- What the draft shortens and the guide must still hold: the whole warning on the dashboard and `--local` from "Before you install, know this"; what running without a local model costs; that pictures for reviews need Playwright and its browser, which the install doesn't include.
- No test reads the README, on purpose (F424 D4): add none. `test_the_docs_link_real_files` in `tests/runner/test_cli.py` checks the new page's links by itself.

### Done when
- `README.md` is the draft, about 110 lines; "Status" and "Known gaps" are gone, and neither it nor the guide speaks of a first install on another computer or of `docs/` missing from the package
- `docs/guide.md` has the nine sections of D9 in that order, under a one-line opening that links the README; nothing the README said is lost but what the line above removes
- in `docs/what-softfield-is.md`: "What sets it apart" is "Highlights" and has the phone, leaving the factory on and notifications as a point; it makes no claim about other tools outside "Compared with", whose tools and links are unchanged; it says which model leads is a setting, Claude's today
- no page says the lead is "always" Claude; "What you need" still lists Claude Code and its subscription
- every link in the three files, its `#part` included, leads to a file and a heading that exist
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
