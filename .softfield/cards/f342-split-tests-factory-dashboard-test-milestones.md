# Milestone F342: Split the card page, thread and conftest tests by page, as F143 did

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-12-03.

## Notes
Split tests/factory_dashboard/test_milestones.py, test_thread.py and conftest.py by page

## Plan (lead, 2026-12-03)
- **Why:** the three files are 3,341, 2,527 and 2,507 lines. F338, Developer attempts lose what they read when big files fill the window, traced f327-01's no-edit stop to reading `test_milestones.py`, `test_thread.py` and `conftest.py` whole (100,277 tokens by step 2); its D4 left this split to a card of its own. 19 ready tickets name one of the three files.
- **The layout gate sets the cut, as in F143** (`layout_problems` in `runner/gates.py`): a test file in `tests/factory_dashboard/` is `test_<module>.py` for a module that exists, and nothing else lives there but `conftest.py`. So a page's tests need a page's module: `factory_dashboard/milestones.py` (1,238 lines, two pages and the review sheet) is split with them. No gate or rule changes.
- **`conftest.py` can't be split by page:** pytest reads one per folder and the gate allows no helper module beside it. "By page" for it means each page's data writers and fixtures go into that page's test file; the conftest keeps what two or more files share.
- **The cost:** F143's five move tickets cost $4.65 in all. These six are of the same kind.
- No mock-up: nothing on screen changes.

## Decisions
- **D1: six modules, flat in the same folders, each with its test file:**
  ```
  factory_dashboard/
    milestones.py        the list: GET /milestones, its rows and charts                     ← test_milestones.py
    card.py              a card's page: GET /milestones/{key}, how it grew, its tickets,
                         the fast lane lever, the shots, the card's note (read_card_doc, _note) ← test_card.py
    sheet.py             a review's sheet wherever it shows: gists, caught, spend, the ideas
                         and their plates (review_ideas, idea_plate), and the thread's
                         review section (Review, _review)                                     ← test_sheet.py
    markup.py            the lead's text as HTML: inline_html, _to_html                         ← test_markup.py
    thread.py            GET /planning/{thread}: header, messages, standing, note box, links   ← test_thread.py
    thread_proposals.py  the proposals on a thread: the strip of steps, each one's standing,
                         the build plates (Proposal, _proposals, BuildPlate, _build_plate)      ← test_thread_proposals.py
  ```
  Templates stay as they are. Expected sizes: `test_milestones.py` about 560 lines, `test_card.py` 1,400, `test_sheet.py` 1,550, `test_markup.py` 420, `test_thread.py` 1,650, `test_thread_proposals.py` 410. Target: no test file over 1,700, no module over 600.
- **D2: move only** (F143 D2). No behaviour, route, template, name or test body changes; every test keeps its name and passes unchanged. A test goes with the module whose function or route it exercises; a page test of a part (an idea plate on the thread, the strip) goes with the part's module.
- **D3: imports run one way:** `markup` ← `sheet` ← `card` ← `thread`; `thread_proposals` may import `markup` and `sheet`; `thread` imports `thread_proposals`; `milestones` imports none of the five. The two lazy imports between `milestones.py` and `thread.py` (`_note`, `_review`) and `app.py`'s lazy `inline_html` become plain imports. Routers are included in `factory_dashboard/app.py`.
- **D4: the conftest keeps what two or more test files use** (ticket 05). A writer or fixture used by one test file moves into that file; shared test helpers stay where they are and are imported, as F143 D3 does. Nothing new goes into the conftest.
- **D5: each move points the tickets it breaks** (F143 D5): a ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, or a worked example in `.softfield/developer.md`, that names a moved `def`, `class`, fixture or test beside its old path names the new path, in `files:`, `tests:` and Context, in the same commit. The one exception is ticket 05, which may change only `tests/` (`tests_only`): ticket 06 points the tickets at its moved fixtures.
- **D6: the routing rule after the split** (ticket 06): F143 D6 already says one page's module, its test file and its template go to the developer. The replan re-routes ready tickets that were the lead's only for spanning `milestones.py` and `thread.py`, and checks the sizes against D1.
- **Builds on** F143's split and the layout gate; adds no mechanism. Makes removable: the lazy imports named in D3.

## Tickets
| # | Id | Who | After | What |
|---|----|-----|-------|------|
| 01 | markup-own-module | lead | – | `markup.py`, `test_markup.py` |
| 02 | sheet-own-module | lead | 01 | `sheet.py`, `test_sheet.py`, from both `milestones.py` and `thread.py` |
| 03 | card-page-own-module | lead | 02 | `card.py`, `test_card.py`; `milestones.py` keeps the list |
| 04 | thread-proposals-own-module | lead | 03 | `thread_proposals.py`, `test_thread_proposals.py` |
| 05 | conftest-keeps-the-shared | lead | 04 | D4 |
| 06 | replan | lead | 05 | D6, ticket 05's D5, sizes, logged here |
