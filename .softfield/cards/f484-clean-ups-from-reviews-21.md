# Milestone F484: Clean-ups from reviews: text escaping, the ticket guide, runner-listed proposals

> **State:** ready · **Origin:** review · **From:** F37 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Notes
- Simpler: `_escape` in `factory_dashboard/merges.py` escapes text by hand, which Python's own `html.escape` does; use that, about 5 lines less. From F37's review.
- Simpler: `runner/instructions/task-writing.md` still opens with "Evidence so far: 5 tasks" and ends with an open question about M2's four tasks, both long overtaken by the numbers under ADR 73; drop both, about 6 lines less in what the lead reads. From F163's review.
- Simpler: `with_mockups` in `runner/planner.py` and `_with_adr_00` in `runner/planner_job.py` each write out the same "Listed by the runner" proposal; make it one small function both call, about 8 lines less. From F165's review.

## Expected outcome
Nothing changes on any page. The links in the lead's words are escaped by Python's own function, the guide to writing tickets loses two parts its later numbers overtook, and a proposal the runner lists for the lead is written in one place.

## Done when
- `factory_dashboard/merges.py` escapes text with `html.escape` only, and a reader sees the same words and links (f484-01)
- `runner/instructions/task-writing.md` has no "Evidence so far" line and no "Open questions" section, and is otherwise as it was (f484-02)
- "Listed by the runner" is written once in `runner/`, for a mock-up and for ADR 00 alike (f484-03)
- all gates pass

## What I found (2027-01-02)
- **All three are still open on main.** No other card or waiting ticket asks for them.
- **`html.escape` isn't quite `_escape`:** it also turns `'` into `&#x27;`. A browser shows the same. Left out with `quote=False`, it would leave `"` alone too, and the text goes into `title="…"`.
- **Where that could show:** `_named` compares the first 12 letters of a card's escaped title with what the lead wrote after the number. Six letters for one apostrophe would leave about 7 real ones to compare: for a card called "It's a page of its own", "F33, It's a start" would wrongly count as naming it. Cutting the title before escaping it keeps 12 real letters.
- **No test reads a raw apostrophe or quote** out of the lead's words on a page without unescaping it first.
- **`factory_dashboard/markup.py` also escapes by hand,** but leaves quotes alone on purpose: not touched. f201-02 (F201, ticket pages render markdown) later changes `_text_with_links` too; either order works.
- **The guide:** the M2 question's fact stays under "Lessons from M2" ("Outcome-style specs … passed as reliably"). The current numbers are in its "At most four Done when lines" bullet. No test reads either part. f319-01 (F319, when a ticket renames a label) adds a bullet elsewhere in the file.
- **The runner's proposal:** `with_mockups` and `_with_adr_00` differ in id, kind, title, path and one sentence. Two tests cover them, but neither checks that sentence. `runner/planner_job.py` already imports `runner/planner.py`. f478-01, f439-02 and f211-02 change other functions there.
- **Sizes:** `runner/planner.py` has 1,582 lines of 2,000 and no file grows much, so no split is needed.

## Decisions
- **D1.** `_escape` goes, and its callers use `html.escape` with its default quoting. `_named` cuts the title to `_SAID_LEN` letters first, then escapes it.
- **D2.** Only the two outdated parts of the guide go; its other lessons stay word for word.
- **D3.** `listed_by_runner` in `runner/planner.py` builds the proposal from its id, kind, title, path and sentence. Both callers keep their own rule for when to list one.
- **Builds on** `html.escape` and the two existing builders; each ticket removes the copy it replaces.

## Tickets
- f484-01-merges-use-pythons-escape (developer, difficulty 2, refactor): D1
- f484-02-ticket-guide-drops-old-evidence (lead, difficulty 1, refactor): D2
- f484-03-runner-listed-proposal-written-once (lead, difficulty 2, refactor): D3

The last two are the lead's because `runner/` is protected. None waits for another.
