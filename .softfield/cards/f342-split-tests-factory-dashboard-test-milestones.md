# Milestone F342: Split the card page, thread and conftest tests by page, as F143 did

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f342-split-tests-factory-dashboard-test-milestones-start`. Report: [`.softfield/reviews/f342-split-tests-factory-dashboard-test-milestones.md`](../reviews/f342-split-tests-factory-dashboard-test-milestones.md).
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
- **D1: eight modules (six until the replan of 2026-12-22), flat in the same folders, each with its test file:**
  ```
  factory_dashboard/
    milestones.py        the list: GET /milestones, its rows and charts                     ← test_milestones.py
    card.py              a card's page: GET /milestones/{key}, how it grew, its tickets,
                         the fast lane lever, the shots, the card's note (read_card_doc, _note) ← test_card.py
    sheet.py             a review's sheet wherever it shows: gists, caught, spend, the ideas
                         and their plates (review_ideas, idea_plate), and the thread's
                         review section (Review, _review)                                     ← test_sheet.py
    markup.py            the lead's text as HTML: inline_html, _to_html                         ← test_markup.py
    thread.py            GET /planning/{thread}: header, reply and note box, archive, star     ← test_thread.py
    thread_messages.py   a thread's messages: Message, the lead's points and their links        ← test_thread_messages.py
    thread_proposals.py  the proposals on a thread: the strip of steps, each one's standing,
                         the build plates (Proposal, _proposals, Standing, _standing,
                         BuildPlate, _build_plate)                                             ← test_thread_proposals.py
    thread_since.py      the since-the-review plate (SinceReview, since_review)                 ← test_thread_since.py
  ```
  Templates stay as they are. Expected sizes: `test_milestones.py` about 560 lines, `test_card.py` 1,400, `test_sheet.py` 1,550, `test_markup.py` 420; from `test_thread.py` as it was on 2026-12-22 (3,342): `test_thread.py` 1,300, `test_thread_messages.py` 1,070, `test_thread_proposals.py` 480, `test_thread_since.py` 510. Target: no test file over 1,700, no module over 600 (D7).
- **D2: move only** (F143 D2). No behaviour, route, template, name or test body changes; every test keeps its name and passes unchanged. A test goes with the module whose function or route it exercises; a page test of a part (an idea plate on the thread, the strip) goes with the part's module.
- **D3: imports run one way:** `markup` ← `sheet` ← `card` ← `thread`; inside the thread, `thread_messages` ← `thread_proposals` ← `thread_since` ← `thread`, and the first three may import `markup` and `sheet`; `proposal` imports `thread_proposals`, no longer `thread`; `milestones` imports none of them. A test helper two of the thread's test files use stays in `test_thread.py`, which imports from none of the new ones. The two lazy imports between `milestones.py` and `thread.py` (`_note`, `_review`) and `app.py`'s lazy `inline_html` become plain imports. Routers are included in `factory_dashboard/app.py`.
- **D4: the conftest keeps what two or more test files use** (ticket 05). A writer or fixture used by one test file moves into that file; shared test helpers stay where they are and are imported, as F143 D3 does. Nothing new goes into the conftest.
- **D5: each move points the tickets it breaks** (F143 D5): a ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, or a worked example in `.softfield/developer.md`, that names a moved `def`, `class`, fixture or test beside its old path names the new path, in `files:`, `tests:` and Context, in the same commit. The one exception is ticket 05, which may change only `tests/` (`tests_only`): ticket 06 points the tickets at its moved fixtures.
- **D6: the routing rule after the split** (ticket 06): F143 D6 already says one page's module, its test file and its template go to the developer. The replan re-routes ready tickets that were the lead's only for spanning `milestones.py` and `thread.py`, and checks the sizes against D1.
- **D7: a size is a target, not a Done when** (replan, 2026-12-22): the files grow between the plan and the build, so a move ticket is done when what it names has moved. Ticket 06 measures against D1.
- **Builds on** F143's split and the layout gate; adds no mechanism. Makes removable: the lazy imports named in D3.

## Tickets
| # | Id | Who | After | What |
|---|----|-----|-------|------|
| 01 | markup-own-module | lead | – | `markup.py`, `test_markup.py` |
| 02 | sheet-own-module | lead | 01 | `sheet.py`, `test_sheet.py`, from both `milestones.py` and `thread.py` |
| 03 | card-page-own-module | lead | 02 | `card.py`, `test_card.py`; `milestones.py` keeps the list |
| 07 | thread-messages-own-module | lead | 03 | `thread_messages.py`, `test_thread_messages.py` (added 2026-12-22) |
| 04 | thread-proposals-own-module | lead | 07 | `thread_proposals.py`, `test_thread_proposals.py` (reworked 2026-12-22) |
| 08 | thread-since-own-module | lead | 04 | `thread_since.py`, `test_thread_since.py` (added 2026-12-22) |
| 05 | conftest-keeps-the-shared | lead | 08 | D4 |
| 06 | replan | lead | 05 | D6, ticket 05's D5, sizes, logged here |

## Replan (lead, 2026-12-22): f342-04 blocked, "the lead ticket changed nothing"
- **What happened:** the job (Sonnet, 31 seconds, $0.30) read the ticket, the card and the files, then stopped without an edit; its last message in `.softfield/var/runs/20261222-180921/claude-lead-ticket-f342-04-thread-proposals-own-module.log` says why. Nothing was refused, no limit was hit, and `task/f342-04-…` has no commit of its own.
- **The cause is the ticket:** its Done when wanted `test_thread.py` at 1,700 lines or less. The file was 2,527 lines on 2026-12-03 and 3,342 on 2026-12-22, after f342-02 had taken 502 out: the since-the-review plate (F382, 509 lines), the remember points (301), the fast lane switch (F380, 163) and the stars (F333) came in between. The tests it names are about 470 lines, which leaves about 2,870.
- **Two gaps in its list, checked in `thread.py`:** `_proposals` needs `_since`, `_state`, `_listing` and `REVISING`, and `_build_plate` takes `Message`; left in `thread.py` they would make a circular import against D3. `proposal.py` also imports `_KIND_COLOR`, `_has_proposals`, `_proposals` and `_standing` from `thread.py`.
- **The F321 section header covers more than F321:** remember points, the since-the-review plate and the stars were added under it with no header of their own. Tickets now name the first and last test of each range.
- **Cost so far:** 01 $0.67, 02 $2.18, 03 $0.96, 04 $0.30.

## Replan (f342-06, 2026-12-24)
**Tickets:** none re-routed. The ready `agent: lead` tickets that name `milestones.py`, `thread.py` or their tests, in `files:` or `tests:`:
- `f268-03-add-a-picture-in-both-boxes`: left; two pages' templates (`planning.html`, `thread.html`) and test files, difficulty 5.
- `f380-06-fix-lane-on-idea-plates-tests`: left; a fix of a fix (f380-05 has `finding:` too), so pre-flight wants the lead. Its "line 1192" now names a test: that line held a sign-off test, outside the F380 section, when the ticket was written.
- `f404-01-sending-rule-one-function`: left; `base.html`, shared by every page, with tests in the desk's and the thread's files.
- `f368-06-fix-planted-to-build-on`: left; `board.py`, no module of D1 (`test_milestones.py` is only in its `tests:`), and a fix of a fix.

**Routing lines:** `known-range.md` (F14's entry) now lists D1's new modules. `task-writing.md` names none, so it is unchanged.

**Moved fixtures (f342-05):** no ready or later ticket and no example in `developer.md` named one. `developer.md` did still place `_since_m4` (moved by f342-08) in `test_thread.py`: fixed.

**Sizes, in lines** (targets: module 600, test file 1,700):

| Module | Lines | Test file | Lines |
|---|---|---|---|
| `milestones.py` | 283 | `test_milestones.py` | 674 |
| `card.py` | 616, over | `test_card.py` | 1,980, over |
| `sheet.py` | 531 | `test_sheet.py` | 1,748, over |
| `markup.py` | 133 | `test_markup.py` | 414 |
| `thread.py` | 284 | `test_thread.py` | 1,173 |
| `thread_messages.py` | 77 | `test_thread_messages.py` | 1,099 |
| `thread_proposals.py` | 297 | `test_thread_proposals.py` | 625 |
| `thread_since.py` | 222 | `test_thread_since.py` | 528 |

- **What would cut `card.py` and `test_card.py`:** moving the memory plate (`memory_vals`, `ask_thread`, `memory_plate` and their helpers, about 100 lines) and its tests (about 320 lines, at the end of the file) to a module and test file of their own: about 515 and 1,660.
- **What would cut `test_sheet.py`:** moving the ideas (`Idea`, `idea_plate`, `review_ideas` and their request states) with their plate and `review_ideas` tests, about 1,200 lines, to `ideas.py` and `test_ideas.py`.

**`tests/factory_dashboard/conftest.py`:** 2,437 lines before f342-05, 1,157 after.
