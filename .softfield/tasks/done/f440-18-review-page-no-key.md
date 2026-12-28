---
id: f440-18-review-page-no-key
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
A proposal's review page goes straight from its header to the key points: no sentence on how to read them and no key to the colours.

### Context
The picture to build is Proposed under "/planning/f440/proposals/plan" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D11 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- In `factory_dashboard/templates/proposal.html`, the whole `{% if kinded %} … {% else %} … {% endif %}` block above the include of `factory_dashboard/templates/_partials/deck_nav.html` goes: both `class="lede"` sentences (the second is an older proposal's) and the `class="kinds-key"` line. `kinded` is still used further down.
- Their rules in `factory_dashboard/static/dashboard.css` go too: `.proposal-page .lede` and the four that start with `.proposal-page .kinds-key`.
- In `tests/factory_dashboard/test_proposal.py`, `test_key_points_show_by_kind_information_first` reads the key's words, and `test_key_points_without_a_kind_show_as_before` reads the older sentence. They now check that both are gone; their other checks stay.

### Done when
- a review page, with kinds or without, has no "Information first", no "Every key point, in plain words", and no "grey edge", "yellow edge" or "orange edge"
- the points keep their order, group headings, coloured edges and tags ("For your information", "Needs a look", "Your choice", "Changes an earlier decision")
- the "Your review" panel still says "Every point is agreed unless you comment on it"
- no `.lede` or `.kinds-key` rule for `.proposal-page` is left in the CSS
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 613
gate_failures: []
tokens: 651745
```
