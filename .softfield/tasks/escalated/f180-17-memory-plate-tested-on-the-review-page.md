---
id: f180-17-memory-plate-tested-on-the-review-page
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: []
finding: f180-cp2-1
area: factory
files:
  - factory_dashboard/milestones.py
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
A memory plate on a card's review page is tested as the owner meets it: on `/milestones/<key>`, under "How the work went", with its tag read whole, and pressing Keep in Chromium turns it "on its way" with its buttons gone.

### Context
Facts from the checkpoint on f180-14:
- f180-14 asked for a test that reads the review's real page; every memory-plate test in `tests/factory_dashboard/test_milestones.py` (from `test_a_sheet_whose_lessons_hold_a_remember_shows_one_memory_plate` on) calls `_to_html` directly, so none proves the page at `/milestones/<key>` draws the plate (it is wired in `milestones.py` near `memories = iter(sheet_memories(detail.signoff, key))`).
- `test_a_remember_plate_on_the_review_page_shows_its_tag` asserts `"Remember"`, `"you"` and `"owner.md"` each somewhere in the HTML; it passes without f180-14's change. The tag is one element, `<span class="tag">` in `factory_dashboard/templates/_partials/memory_line.html`; its text is `Remember · you · owner.md`.
- `test_idea_on_its_way_guards_textarea_and_lead_words` greps `factory_dashboard/static/idea.js` for `if (textarea)`. Browser tests exist: `open_page` and `watch_requests` in `tests/factory_dashboard/conftest.py`; `test_pulling_the_lever_posts_its_request_and_shows_it_on_its_way` in `test_milestones.py` opens a card page in Chromium, clicks, and reads the stored request. The source-grep test goes once the browser test covers it.
- `memory_vals` in `factory_dashboard/milestones.py` still has a `suggestion.scope == "everywhere"` case; no scope is named `everywhere` (`memory.target` in `runner/memory.py` refuses it). Remove the case and its mention in the docstring.

### Done when
- on `/milestones/<key>` for a card whose sheet's "How the work went" holds `> Remember (you): Keep a replan ticket after any chain of moves.`, the plate's tag text is exactly `Remember · you · owner.md`, and its Keep posts kind `remember` to the factory's project
- in Chromium on that page, pressing Keep stores one open `remember` request whose value has `"keep": true`, and the plate then has the `on-its-way` class, no `.actions`, and its "On its way" line shown
- `memory_vals` has no `everywhere` case
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: BLOCKED: needs-file
attempts: 3
tokens: 7413136
logs: .softfield/var/runs/20261209-142402/f180-17-memory-plate-tested-on-the-review-page
```
