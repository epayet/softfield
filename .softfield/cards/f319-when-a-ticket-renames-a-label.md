# Milestone F319: Rename tickets name the tests that still hold the old words

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F297 · **Edited:** no
> Planted by the owner on 2026-11-28.

## Notes
When a ticket renames a label, the developer should search the tests for the old words too, because a "not in the page" check on the old label passes forever once nothing shows it. From F297's review.

## Plan

**Expected outcome.** A ticket that renames or removes words on a page names, in its Context, each test line that still holds the old words and says what it becomes. The developer changes those lines instead of having to find them, so no "not in the page" check is left testing words nothing shows.

**Why the ticket, not the developer.** The developer was already told, three times: f297-01's Context said "update the tests that name the old labels", `.softfield/developer.md` note 14 says to search every test file for the old assertion, and its worked example on moved styles ends "a 'not in row' check follows the new name, or it can't fail". f297-01 still missed three negative checks (the review fixed them in 3 lines). A generic "update the tests" leaves the search to the local model, which does what the ticket pins and no more (`runner/instructions/task-writing.md`, "Weak at: Unstated cases"). The lead already greps for the old state in two like cases (a second form on a page, a reversed order: task-writing.md "Before committing a spec"); a rename is the third.

## Decisions
- **D1. The rule goes to the lead's craft,** as one bullet under "Before committing a spec" in `runner/instructions/task-writing.md`, beside the f14-03 and f185-01 ones: before a ticket renames or removes words a page shows (a label, a button, a line), grep the tests for the old words; name each test that holds them in Context with what it becomes (a negative check on the old words turns into a positive check on the new ones, in the same item), and list its file in `tests:`. F297's f297-01 is the dated story.
- **D2. The developer's note widens, no new note.** `.softfield/developer.md` is at its 15-note budget (ADR 07). Note 14's first line becomes "When the ticket changes what a page shows or says (a box drawn where it was hidden, a label renamed)", with `"old label" not in` added to its grep examples. Nothing else in the note changes.
- **D3. No gate.** A check that fails a `not in` on words no source file holds would also fail the right ones (escaped text, a word that must never show). Two lines of craft are cheaper; if a review finds this again after them, that is the moment for a gate, through an ADR.
- Builds on the "Before committing a spec" list and note 14; adds no mechanism, so nothing becomes removable.

## Tickets
- `f319-01-old-words-in-the-tests` (lead): D1 and D2.
