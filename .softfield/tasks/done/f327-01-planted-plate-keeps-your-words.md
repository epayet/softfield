---
id: f327-01-planted-plate-keeps-your-words
milestone: f327-when-i-plant-an-idea-with
difficulty: 2
depends_on: []
files:
  - factory_dashboard/milestones.py
  - factory_dashboard/templates/_partials/idea.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
A review's idea plate that was planted (or is on its way, or was refused) with words the owner changed shows those words, tagged "your words", with the lead's first line under them; a plant sent as the lead wrote it looks as it does today.

## Context
- Read `.softfield/cards/f327-when-i-plant-an-idea-with.md`, D1 to D5.
- The picture to build: `.softfield/cards/f327-mockup/your-words-planted.html` (Proposed).
- `Idea` and `review_ideas`, `_update_idea_state`, `_normalise_idea_text`, `idea_vals` are in `factory_dashboard/milestones.py`; the matched request row's `value` is JSON holding `text`.
- The plate: `factory_dashboard/templates/_partials/idea.html`. Its editing pieces (the `yours` tag span, `.lead-words`, the Edit first `onclick`) are F302's; reuse their classes. Each control finds its plate with `closest('.idea')`; add no `<script>` block (see `.softfield/developer.md`).
- The plate's CSS is under `.idea` in `factory_dashboard/static/dashboard.css`; the one new rule is `.idea q.mine { white-space: pre-line; }`.
- Existing plate tests: `tests/factory_dashboard/test_milestones.py` (`review_ideas`) and `tests/factory_dashboard/test_thread.py` (the rendered plate, Edit first). Follow them.

## Done when
- `Idea` has `sent: str | None`: the matched plant's words with a trailing "From <key>'s review" line (any dots after it) removed and outer spaces stripped, set only when they differ from the idea's text under `_normalise_idea_text`; None otherwise and when nothing matched
- a planted plate with `sent` shows `sent` in its quote with class `mine`, " · your words" in its tag, and "The lead wrote: “…”" (the idea's text cut at 80 characters, as F302's line) above the Planted link
- an on-its-way plate and a refused plate with `sent` show the same quote, tag and lead's line
- on a refused plate with `sent`, Edit first opens the box with `sent` followed by " From <KEY>'s review." (the shape `idea_vals` builds), and Put them back still restores the plain plant text (the lead's words and source)
- a plant whose words equal the lead's, or differ only in spaces, a final full stop or the source line's dots, draws the plate exactly as today
- tests cover: `review_ideas` with an edited, an unedited and a dots-only plant; the planted, on-its-way and refused plates with `sent`; the refused plate's Edit first opening with the sent words
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: stopped)
attempts: 3
tokens: 1205024
logs: .softfield/var/runs/20261201-174207/f327-01-planted-plate-keeps-your-words
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
