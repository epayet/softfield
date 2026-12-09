---
id: f180-11-preferences-apart-from-craft
milestone: f180-how-does-one-mould-their-taste
difficulty: 4
depends_on: []
agent: lead
files:
  - runner/instructions/author/owner.md
  - runner/instructions/author/engineering.md
  - runner/instructions/lead.md
  - .softfield/project.md
  - .softfield/cards/f180-how-does-one-mould-their-taste.md
tests:
  - tests/runner/test_prompts.py
---

### Goal
Sort the author's `owner.md` into four places. How the factory works moves into `lead.md`, which ships to every owner. Taste for Softfield's own dashboard moves into Softfield's `.softfield/project.md`. Engineering taste true of any code moves into a new shipped default, `runner/instructions/author/engineering.md`. `owner.md` keeps only preferences about working with this owner. Each author file is clearly labelled as one person's default that anyone can replace.

### Context
Read `.softfield/adr/59-the-factory-remembers-what-you-approve.md` items 1 and 8, and `.softfield/cards/f180-how-does-one-mould-their-taste.md` D11.
- Sort each line of `runner/instructions/author/owner.md` with one test: "would a different owner want this otherwise?" If no, it's craft: move it into `runner/instructions/lead.md`. If it's about how Softfield's dashboard looks or reads, move it to `.softfield/project.md`. If it's about how any software should be built (low ceremony, simplest structure first, the splits turned down), move it to the new engineering.md. If it's about working with this owner, it stays.
- Put each craft line in the `lead.md` section(s) whose roles need it. `SECTIONS` in `runner/prompts.py` maps roles to sections, and owner.md was pasted into every role. Merge it with a line that already says the same, rather than adding a repeat.
- Keep the dates and the owner's quoted words. Change no rule's meaning: this is a move, not a rewrite. engineering.md stays under 1,000 words, because developers will read it (f180-13).
- Open both author files with the same plain paragraph: these are the author's, shipped as a default. Yours replace them whole in `~/.config/softfield/` (owner.md for working with you, engineering.md for your engineering taste; bring your own file by putting it there). The first line you keep on the Memory page starts your file from this one. How the factory works is in `lead.md`, the same for everyone.
- Log every line's destination under `## Split (f180-11)` in the card doc, one bullet each: its first words and where it went.

### Done when
- every line of the old `owner.md` is in exactly one of the four files, and the card's log lists each one
- both author files open with the paragraph above; neither holds a line a different owner would want the same way, and engineering.md holds nothing about Softfield
- `tests/runner/test_prompts.py` passes (it reads `lead.md`'s real headings)
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
