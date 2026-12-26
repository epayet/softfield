# Milestone F303: A size limit for every Python file, with splits planned, not improvised

> **State:** done · **Area:** factory · **Origin:** review · **From:** F290 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f303-from-a-factory-suggestion-add-a-start`. Report: [`.softfield/reviews/f303-from-a-factory-suggestion-add-a.md`](../reviews/f303-from-a-factory-suggestion-add-a.md).
> Planted by the owner on 2026-11-25.

## Notes
from a factory suggestion: "Add a check that fails when a module in runner/ passes 1,800 lines, or imports a module above it outside a function, so runner/loop.py can't grow back into one file."

but configurable number of lines (why 1800?) and for any python code. i do like the idea to ensuring code files don't get massive, the work around it should make sense logically and within the architecture rather than dumb workarounds

## Plan (lead, 2026-11-25)
- **Why:** `runner/loop.py` went from 1,487 lines at F290's end to 1,756 the same day; `runner/requests.py` is 2,538. About 60 imports of the project's own modules hide inside functions to dodge import cycles. Nothing stops either growing, and ADR 52's review only notices after the fact.
- **The rule is [ADR 55](../adr/55-a-file-at-its-size-limit-is-split-by-plan.md):** a configurable size check for every Python file, every line counted; no import of the project's own modules inside a function; a ticket that trips either is blocked and the fix is planned, never improvised.
- **Revised with the owner (2026-11-26):** comments count (every line does); the import check forbids own-module imports in functions, with today's counted down to zero.
- **Tickets** (all lead: `runner/`, `AGENTS.md` and the instructions are protected): the two checks, then blocking at once (developer tickets, then lead tickets), then the written rules (how to split and plan ahead; how to answer a block). Listed under "Tickets".
- **No mock-up:** nothing on screen changes; a blocked ticket's reason shows where every block's reason already does.

## Decisions
- **D1: size settings,** in `Checks` (`runner/config.py`), read from `[checks]` of `.softfield/project.toml`: `max_lines: int = 0`, `max_test_lines: int = 0` (0 = no check), `over_limit: tuple[str, ...] = ()` (repo-relative paths). Softfield's `project.toml` sets 2,000 and 4,000, and `over_limit` names every file the check finds over them on the day f303-01 runs. On 2026-12-26: `runner/requests.py`, `runner/loop.py`, `runner/session.py`, `tests/runner/test_loop.py`, `tests/runner/test_requests.py`, and `test_overview.py`, `test_app.py`, `test_planning.py`, `test_board.py` in `tests/factory_dashboard/`.
- **D2: the size check,** `size_problems(repo: Path) -> list[str]` in `runner/gates.py`, beside `layout_problems`, over `git ls-files '*.py'` less `dependency_dirs`; every line counts (`len(text.splitlines())`). A file under one of `test_dirs` takes `max_test_lines`, any other `max_lines`. One line per problem: `<path>: <n> lines, over the limit of <m>`, or `<path>: <n> lines, under the limit of <m>: remove it from over_limit`. check-all's check and the gate are both named `size`, right after `layout`.
- **D3: import settings:** `imports_at_top: bool = False` and `imports_in_functions: Mapping[str, int]` (from `[checks.imports_in_functions]`, path → today's count). The project's own modules are the top-level names of its tracked Python files and packages (`runner`, `factory_dashboard`, `tests` here).
- **D4: the import check,** `import_problems(repo: Path) -> list[str]` in `runner/gates.py`, with `ast`: an `Import` or `ImportFrom` of an own module (or a relative one) anywhere but the module's top level counts, except under `if TYPE_CHECKING:`; test code (`is_test_code`) is skipped. A file's count over its allowance (0 when unlisted) is `<path>:<line>: imports <module> inside a function (<n> here, <m> allowed)`, naming each such line; a count under its allowance is `<path>: <n> imports in functions, <m> allowed: lower it to <n>`. Named `imports`, right after `size`.
- **D5: a structure failure blocks at once** (ADR 55 item 6): in `run_task` (`runner/developer_job.py`) when the attempt's `size` or `imports` gate fails, and in the lead ticket's settling (`runner/lead_job.py`) when either is among check-all's failures, the ticket goes through `block` with the check's first problem line and "it needs a planned split" (size) or "it needs a planned move of the shared code" (imports); the branch keeps the work. No retry, direction, step-up or escalation.
- **D6: builds on** `Checks`, `layout_problems`'s shape, `block` and ADR 29's look; **makes removable:** nothing in the code now (F290 D8's sizes were a plan, not a setting); the `# runner.x imports this module` comments go with their imports, in the removal card.

## Tickets
- f303-01-size-check (lead)
- f303-04-imports-at-top (lead): after 01
- f303-02-size-blocks-at-once (lead): developer tickets, after 04
- f303-02-checks-block-at-once (lead): lead tickets, after the one above
- f303-03-how-to-split (lead): what a split or a move is (`AGENTS.md`) and planning it ahead (`lead.md`, `prompts.PLANNER`), after 04
- f303-03-how-to-fix (lead): never working around a block, and answering one with a move-only ticket first, after the one above
- f303-05-plant-a-cards-seed (lead): added by the replan below

## Replan (lead, 2026-12-01)
- **Why:** the owner pressed Plant it on this thread's three seeds (split `runner/requests.py`, split the big test files, remove the hidden imports) on 2026-11-26. All three were refused: "the general thread has no proposal seed-…". The Plant button posts `general/<id>` on every thread (`factory_dashboard/templates/proposal.html`), and the runner plants only the general thread's seeds (`_seed`, `runner/requests.py`). The refusal shows nowhere, because the request carries no words, so the seeds simply came back open.
- **Added:** `f303-05-plant-a-cards-seed`: a card thread's seed plants and settles like a general one. Off this card's theme, but it unblocks this card's own seeds, and this was the only working route: a seed proposing the fix couldn't be planted either.
- **Not in it:** making a refused press visible. That changes what the thread shows, so it is proposed as its own card, with a mock-up when it is planned.

## Replan (lead, 2026-12-26)
- **Why:** f303-01 was blocked after 41 seconds with nothing changed ($0.38; the branch has no commit). It was written on 2026-11-26 and ran a month later. Its Done when said the five files listed that day are the only ones over the limit; nine are now, so the check could not pass, and the lead stopped rather than change the ADR's list.
- **Lines on 2026-12-26** (limit 2,000 code, 4,000 tests): `runner/requests.py` 3,183, `runner/loop.py` 2,438 (1,756 when planned), `runner/session.py` 2,247 (1,784); `tests/runner/test_loop.py` 10,935, `tests/factory_dashboard/test_overview.py` 6,427, `test_app.py` 6,163, `tests/runner/test_requests.py` 5,712, `test_planning.py` 4,590, `test_board.py` 4,124. Next closest: `runner/metrics.py` 1,620 and `tests/factory_dashboard/test_line.py` 3,648 (within 10%).
- **f303-01 comes back** with the list taken from the check on the day it runs. Same limits.
- **f303-04 had the same fault, and a second one:** "about 60" imports in functions is about 80 now, so its counts are taken on the day too. D4 also counted test files, where a text search finds over 400; test code is now skipped, since nothing imports a test.
- **ADR 55** gets three short amendments (items 3, 4 and 9) saying so.
- **Turned down:** splitting the four new files before the check starts (others pass the limit meanwhile); limits of 2,500 and 5,000 (`runner/loop.py` would have 62 lines of room); holding a listed file at its size of that day (nearly every runner ticket touches `runner/loop.py` or `runner/requests.py`, so most would be blocked until the splits land).
- **The split seeds** are rewritten with today's files. They can be planted once f303-05 has merged (`_seed` in `runner/requests.py` still refuses a card thread's seed).
