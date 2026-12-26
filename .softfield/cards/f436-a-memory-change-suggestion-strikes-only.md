# Milestone F436: A memory suggestion shows the whole line it replaces, and what changes

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f436-a-memory-change-suggestion-strikes-only-start`. Report: [`.softfield/reviews/f436-a-memory-change-suggestion-strikes-only.md`](../reviews/f436-a-memory-change-suggestion-strikes-only.md).
> Planted by the owner on 2026-12-25.

## Notes
A memory change suggestion strikes only the top line I think rather than everything it suggest replacing so it's hard for me to compare and see if the suggestion is better. Also the action button is 'change' which is ambiguous meaning doing the change or change the suggestion like edit

## Outcome
A memory suggestion that changes a line shows the whole line as it is now and the line it would become, with the words that go struck and the new words highlighted. Its button says "Use the new line", so it can't be mistaken for Edit.

## Done when
- a waiting Change shows "Now", the whole line from the file, and "Would become", the new line, with only the differing words marked; on the Memory page, a review, a thread and a weekly report
- a waiting Forget strikes the whole line that goes
- a Change's button reads "Use the new line", and "Use my words" while Edit is open
- a suggestion whose line can't be found says so before a press, and offers no button that would fail
- a suggestion that quotes a line without its bold is found and can be kept: F420's, waiting now, is refused today

## Decisions
- **D1. The current line is read from the file when the plate is drawn,** through `memory.current_line(conn, suggestion) -> str` in `runner/memory.py`, which uses the rule the runner applies (`_the_line`). So what is struck is exactly what goes. Nothing is stored, and the suggestion's form (`the start of the old line → the new line`) stays.
- **D2. Finding a line ignores bold and code marks, second:** first as written, as today; only when nothing matches, without `**` and backticks on both sides. The runner and the plate both get this. No line, or several, is still refused.
- **D3. The comparison** is `compare(old, new) -> tuple[Markup, Markup]` in `factory_dashboard/compare.py`, by words, with the standard library's `difflib`. Marks are dropped, so both lines read as plain words. Under four unchanged words between two changes join them; under half in common, the whole line is struck and the whole new one highlighted.
- **D4. The plate:** two captioned boxes, "Now" and "Would become", stacked on a phone and side by side where they fit. Struck words are muted; new words sit on `--memory-wash`, a new token mixed from `--memory`. No red or green: those are statuses. A kept or dropped plate stays as it is today, since the file has moved on.
- **D5. The words:** a Change's main button is "Use the new line" ("… again" once refused), "Use my words" with Edit open. Remember, Forget, Edit, Ask the lead and Drop keep theirs. This replaces F180 D14's verb button for a Change only. The request sent doesn't change.
- **D6. A line that can't be found** shows the suggestion's own start with "…", and "Can't be done:" with the reason. The main button and Edit aren't drawn, as Edit changes only the new words. Ask the lead and Drop stay.
- **Builds on** the memory plate (F180 D6, D14, D15) and the runner's `_the_line`. **Makes removable:** nothing beyond the old button words and the strike on `.old`, which 03 replaces. One small module is added; no table, setting, request kind or page.

## Before and after
- `/memory`
- `/milestones/f420-now-that-that-we-can-safely`

Mock-up: [`.softfield/cards/f436-mockup/now-and-new.html`](f436-mockup/now-and-new.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | the-line-a-suggestion-acts-on | lead | 3 | – | D1, D2 |
| 02 | compare-two-lines | developer | 3 | – | D3 |
| 03 | now-and-would-become | lead | 4 | 01, 02 | D2–D6 |

## What the plan rests on (read 2026-12-25)
- **Why only a few words are struck:** a Change is written as `<the start of the old line> → <the new line>` (`runner/prompts.py`, ADR 59 item 2), and `_partials/memory_line.html` strikes that start (`memory.old`). The rest of the old line is never read for the plate. Keeping it replaces the whole line (`edit` in `runner/memory.py`).
- **Exactly one line goes:** sub-points under a changed line stay in the file. The strike shows the one line, which is the truth.
- **F420's waiting suggestion can't be kept today:** its start is `Show what the owner asked for at once`, the line in `.softfield/project.md` opens `**Show what the owner asked for at once**`, and `_key` takes off the bullet but not the bold, so `_the_line` refuses it. F424's, the other one waiting, is found.
- **The button's history:** F180 D14 replaced "Keep" with the verb, because "Keep" on a Change didn't say which line is kept. "Use the new line" answers both complaints.
- **Same plate, other cards:** F435 (idea, planned) turns Drop into "Drop…" with a reason; F432 (ready) tidies Ask the lead in `factory_dashboard/static/idea.js`; F433 (ready) fixes the plate's edges on a weekly report. None shows the old line or renames this button, and no order between them is needed.
- **Ruled out:** asking the lead to quote the whole old line (longer suggestions, and a copy that can be wrong or out of date); striking the whole old line whatever changed (in F420's, only six words of a long line go, so you would still have to hunt for the difference).
- **03 is the lead's:** f180-19, the last change to this plate's Edit, failed three developer attempts.
