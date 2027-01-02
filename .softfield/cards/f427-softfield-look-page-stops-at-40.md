# Milestone F427: softfield look page starts a long page from a heading or a position

> **State:** done · **Area:** factory · **Origin:** review · **From:** F121 · **Edited:** no
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f427-softfield-look-page-stops-at-40-start`. Report: [`.softfield/reviews/f427-softfield-look-page-stops-at-40.md`](../reviews/f427-softfield-look-page-stops-at-40.md).
> Planted by the owner on 2026-12-24.

## Notes
`softfield look page` stops at 40,000 characters, so a review can't read the lower half of the Memory page: let it start from a heading or a position. From F121's review.

### From F452: Let a review read one part of a long page: `softfield look… (merged by the lead on 2026-12-26)
Let a review read one part of a long page: `softfield look page` stops at 40,000 characters, so F424's review never reached the README at the bottom of the Memory page; let the address name a section, such as `/memory#part-project` (`runner/look.py`).

What was said on F452's thread:
Asked: let a review read one part of a long page, by naming a section in the address, such as /memory#part-project. F424's review never reached the README at the bottom of the Memory page, because a look stops at 40,000 characters.
Answered: it is the same need as F427, whose option starts a look at given words or at a position.
Still open: whether the look should also take a section named in the address (the part after #), which F427's plan doesn't cover.

## Goal
A review or a planner can read any part of a long dashboard page: `softfield look page /memory --from "Known range"` starts at that heading, `softfield look page /memory#part-project` starts at that section, and `--from 40000` goes on where the last look stopped.

## What happens today
Read on 2026-12-24, live database:
- `/memory` is 246,232 characters as text; `look page` prints the first 40,000, about a sixth. The cut falls inside the third file (`known-range.md`), so Softfield's and the project's own files are never reached.
- `page` in `runner/look.py` cuts at `MAX_PAGE` and says `(cut: the first 40000 of 246232 characters)`, with no way to go on.
- Each file is on the page twice, Formatted and Raw (`factory_dashboard/templates/memory.html`), and both are printed, Raw as one long line. File names there are plain `div`s, not headings.
- Read on 2026-12-26: `softfield look page /memory#part-project` drops the part after `#` without a word and prints the page from its top. Most of the dashboard's blocks have an `id` a section can name (`#findings`, `#tickets`, `#part-project`).

## Decisions
- **D1. One option, `--from <words or number>`.** Digits only: the number of characters to skip. Anything else: start at the first line that is exactly those words, else the first line that begins with them, upper and lower case alike. Lines, not HTML headings, so a file's name on the Memory page works too.
- **D2. The cut line says how to go on:** `(cut: characters 40000 to 80000 of 246232; go on with --from 80000)`. The last part of a page read with `--from` ends with `(characters 240000 to 246232 of 246232)`. A page printed whole has neither line, as today.
- **D3. The limit stays at 40,000 characters a look.** A review pays for what it reads, so it picks the part it needs.
- **D4. Built on and removable:** it builds on `page` in `runner/look.py`. Nothing becomes removable. The prompts don't change: the cut line teaches the option where it is needed, and the jobs' tool list already allows everything after `softfield look`.
- **D5. A section in the address (from F452).** `/memory#part-project` starts at the element with that `id` and goes on to the end of the page or the cut; it doesn't stop at the section's end. Words given with `--from` are looked for from the section on; a number counts from the top of the page and decides alone, so the cut line's `--from` works with the same address. A section that isn't there is refused in one plain line, never answered with the top of the page.

Ruled out: raising the limit (the whole Memory page would be about 60,000 tokens, by the usual four characters a token), and dropping the Raw copy from the text (it halves this one page, which would still be cut).

A position can shift by a few characters between two looks, because the top bar's words change ("running 9 min", "running 10 min").

## Tickets
- `f427-01-look-page-from` (lead: `runner/` is protected): D1 to D3 and D5, test-first.

## Done when
- `softfield look page /memory` ends by naming the next `--from`, and following it from look to look reaches the end of the page.
- `softfield look page /memory --from "Known range"` starts at that heading.
- `softfield look page /memory#part-project` starts at the project's own part, and a section that isn't on the page is refused.
