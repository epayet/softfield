# Milestone F435: Drop a memory suggestion with a reason, which the next suggestions read

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f435-when-i-drop-a-memory-update-start`. Report: [`.softfield/reviews/f435-when-i-drop-a-memory-update.md`](../reviews/f435-when-i-drop-a-memory-update.md).
> Planted by the owner on 2026-12-25.

## Notes
When I drop a memory update suggestion I want to add why I don't like it and I want the factory to improve giving suggestions using that

## Outcome
Dropping a memory suggestion takes an optional reason, and every job that writes suggestions reads your latest drops and reasons first. When your reasons repeat, the weekly report proposes a lasting rule for you to keep or drop. Suggestions are principles that guide future work, not what one incident taught.

## Done when
- a waiting or refused memory plate shows "Drop…" in place of Drop; it opens a "Why not? (optional)" box and a Drop it button, on the review, the thread, the Memory page and the weekly report
- Drop it, with or without words, shows the plate on its way at once, saying it will be dropped, with your reason when you gave one
- once dropped, the plate on the review, the thread and the report is grey and says "Dropped" with your reason; on the Memory page the line leaves Waiting for you, as today
- the prompts of a milestone review, a planner reply and the weekly report list your latest drops with their reasons, the ones dropped before this card included ("no reason given")
- the weekly report turns a reason given twice or more into at most one suggestion: a Remember line about how to suggest, or an idea for the factory
- a milestone review, a planner reply and the weekly report are told to suggest principles only: an engineering line from a review names two cards it would have helped, and no suggestion is the normal result

## Decisions
- **D1. The reason travels in the `remember` request that Drop already sends:** its JSON value gains `"why"`, the box's words, trimmed, `""` when empty. The runner's `_remember` and the result `dropped` don't change, and no file is written. A request without `why` (every drop before this card) reads as no reason. Reasons are never refused for their length; the readers cut them (D2).
- **D2. Reading drops** (`runner/memory.py`, from `owner_requests` alone):
  - `Drop`, a frozen dataclass: `suggestion: Suggestion`, `why: str`.
  - `drops(conn, project: str | None = None, limit: int = 15) -> list[Drop]`: suggestions whose latest `remember` request has `keep` false and is open or `dropped`. With `project`, only the scopes `you`, `engineering` and that project; None means every scope. Up to `limit`, those with a reason chosen before those without, newest first within each.
  - `drop_reason(conn, suggestion) -> str | None`: None when the suggestion's latest request isn't a drop (open or done), else its reason, maybe `""`.
  - A value that can't be read is skipped, never an error.
- **D3. The jobs' text** (`dropped_lines(drops) -> str` in `runner/prompts.py`): empty with no drops, else a short heading, how to use it, and one line each: `- engineering, F407's review: "<the line, cut to 160 characters>" · why: <the reason, cut to 300>`, or `· no reason given`. How to use it: don't suggest these again in other words; a reason applies to lines like it, not to a whole subject; no suggestion is better than a weak one. It is appended after the review's prompt (`runner/milestone.py`), goes in through a `drops` argument of `planner.prompt`, and follows the memory files in `report_prompt`. Text goes in after `.format` or as a value, so a brace in a reason breaks nothing.
- **D4. Lasting lessons go through you.** The list holds only the latest drops. The weekly report (which reads 40, every scope) proposes at most one suggestion from reasons that repeat, and you keep or drop it. Nothing rewrites the prompts by itself (ADR 59 item 2).
- **D5. The plate** follows F357's "Turn down…" fold: same box, same words, same CSS. So 02 waits for f357-02.
- **D6. Builds on** the `remember` request (F180 D3), its plate (F180 D6) and F357's fold. **Makes removable:** the one-press Drop button, replaced in 02. No table, setting, request kind or page is added.
- **D7. The bar for a memory line** (owner, 2026-12-25: "usually too narrow or specific to one thing that happened. Especially for the engineering one, these should be principles to follow"). Written once, in `PLAIN_MEMORY`:
  - A line guides work nobody has thought of yet. Take the incident out: if what is left doesn't help someone building something unrelated, it isn't a memory line. It stays a lesson in the review, or becomes a quoted plant when a check can hold it.
  - `engineering` is the strictest: a principle for any project, not a test recipe or one tool's trap. For the other scopes, it must apply to more than one future card.
  - Read the file first: a line already there that covers it means no suggestion; one that nearly does means a Change that widens it, not a second line.
  - No suggestion is the normal result.
  - Example. Too narrow (dropped, F400's review): "a test of 'it doesn't move' measures before the action and after it". The principle behind it: "a test must be able to fail: see it fail without the change, and check what the person really gets".
- **D8. A principle needs more than one incident.** In a review, the lesson names two cards the `engineering` line would have helped, before the quoted line; with one card, no line. The weekly report, which reads all the week's reviews, proposes at most one `engineering` principle from lessons that two or more share. A rule the owner states themself needs no second card. This tightens ADR 59 item 2 and changes none of it: the same places suggest, in the same form.

## Before and after
- `/milestones/f407-there-s-a-new-model-for`
- `/memory`

Mock-up: [`.softfield/cards/f435-mockup/drop-with-why.html`](f435-mockup/drop-with-why.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | suggestions-read-your-drops | lead | 4 | – | D1–D4 |
| 02 | drop-with-a-reason | lead | 4 | 01, f357-02 | D1, D5 |
| 03 | suggest-principles-only | lead | 3 | – | D7, D8 |

## What the plan rests on (read 2026-12-25)
- **Drops so far:** 27, none with a reason, since `_remember` in `runner/requests.py` returns `dropped` and `memory_vals` in `factory_dashboard/card.py` sends none. Of the 24 lines decided from milestone reviews, 4 were kept (F366, F384, F256 and travel-companion's M48) and 20 dropped.
- **Why they were dropped** (the owner's answer, 2026-12-25): too narrow, or about one thing that happened, the engineering ones most. The database agrees: of 20 `engineering` lines from milestone reviews, 3 were kept (F366, F384, F256) and 17 dropped. At least six of the 17 (F324, F400, F380, F65, F355, F298) are one principle, "a test must be able to fail, and checks what the person really gets", written as six recipes. Two of the three kept (F384, F256) are the same principle too, so the thread suggests folding them into it.
- **Ruled out for D8:** no `engineering` lines from reviews at all. Three were worth keeping, and a review can read earlier ones to find its second card.
- **No job reads past answers:** `REVIEW`, `REPORT` and the planner's prompt say how to write a memory line (`PLAIN_MEMORY`), not what was dropped. Kept lines do reach every job, in the files themselves.
- **"Ask the lead" has not been used on a suggestion** (no open or done `plan_message` with `about`).
- **Same plate, other cards:** F432 (ready) tidies Ask the lead in `factory_dashboard/static/idea.js`; F436 (idea) is about how a Change reads and its button's name. Neither asks for a reason. F357 (ready) does the same for a review's ideas, with another request (`turn_down`) and list; its ticket 04 also asks the weekly report for a rule from repeated reasons, so 01 shares that wording if 04 is built first.
- **Ruled out:** a one-press Drop with a second "say why" button (a fifth button on the plate, and unlike F357); a reason asked for after the drop (a second request, and the line has left the Memory page by then); preset reasons to tap (no reasons collected yet to choose them from).
- **02 is the lead's:** f180-19, the last box added to this plate, failed three developer attempts and was escalated.
