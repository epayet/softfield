---
id: f436-03-now-and-would-become
milestone: f436-a-memory-change-suggestion-strikes-only
area: factory
difficulty: 4
agent: lead
depends_on: [f436-01-the-line-a-suggestion-acts-on, f436-02-compare-two-lines]
files:
  - factory_dashboard/card.py
  - factory_dashboard/templates/_partials/memory_line.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_memory.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_memory.py
  - tests/factory_dashboard/test_reports.py
---

### Goal
A Change plate shows the whole line as it is now and the line it would become, with the differing words marked, and its button says "Use the new line".

### Context
Build Proposed in `.softfield/cards/f436-mockup/now-and-new.html`; the rules are D2 to D6 in `.softfield/cards/f436-a-memory-change-suggestion-strikes-only.md`.
- `memory_plate` in `factory_dashboard/card.py` draws the plate everywhere (the Memory page, a review, a thread, a weekly report). It gets the current line from `memory.current_line` (f436-01) and the two marked lines from `compare` (f436-02's new module beside it).
- Keep the class `old` on the old line's words and the `<q>` element round the new line's: `factory_dashboard/static/idea.js` reads the new line from `q` for Ask the lead's quote, and hides `q` and every `[data-view]` while Edit is open. Give the new line's box `data-view`, so its caption goes too. The script needs no change.
- In `factory_dashboard/static/dashboard.css`, `--memory-wash` joins the tokens beside `--memory`, mixed from it so both themes work. Drop the line-through from `.idea.memory .old`: `del` carries it.
- F435 (Drop with a reason) may have changed the Drop button on this plate: leave it as it is found.
- Existing tests that read "Change", "Change again", "Change to this" or the old line's text follow the new words. The plates whose test data names a line that isn't in the test's file need that line written to it. A test writes its own files, never this repo's.

### Done when
- a waiting, refused or on-its-way Change shows "Now" with the whole current line and "Would become" with the new one, their differing words in `del` and `ins`; a Forget shows "Now" with the whole line in one `del`
- a Change's buttons read "Use the new line", or "Use the new line again" once refused; with Edit open, "Use my words", with the hint "Your words replace the line under Now." The request sent is the same as before
- when the line can't be found, the plate shows the suggestion's own start with "…", says "Can't be done:" and the reason once, and has no main button and no Edit; Ask the lead and Drop stay
- a kept or dropped plate looks as it does today, its old line's start ending in "…"
- Ask the lead still quotes the new line in full, without tags
- browser tests: struck words have a computed `line-through` and new words a background other than the plate's; at 390 px wide the two lines are stacked and nothing scrolls sideways; on the Memory page at 1280 px they are side by side
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
