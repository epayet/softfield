---
id: f382-02-since-the-review-plate
milestone: f382-on-a-planning-signoff-page-if
difficulty: 3
depends_on: [f382-01-since-the-review-data]
agent: developer
files:
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
At the top of a card waiting for sign-off, a "Since the review" plate shows what happened since the review, so the owner sees at a glance whether the lead answered and whether anything changed.

### Context
Read `.softfield/cards/f382-on-a-planning-signoff-page-if.md` (D4) and build Proposed in `.softfield/cards/f382-mockup/since-the-review.html`: the plate, its lines, its drafts and its Sign-off line. Its dashed green outlines and notes belong to the mock-up, not the page.
- `factory_dashboard/templates/thread.html`: the `since` value f382-01 passes. The plate goes in `<header id="card">` right after the merge links, before the include of `factory_dashboard/templates/_partials/card_steps.html`. Follow the `build_plate` block and its `card-head-note` in the same header. The `draw(msg)` macro's lead article gets `id="latest-reply"` on the lead's latest message only; "Read the reply ↓" links to it and shows only when a line is the lead's.
- An owner line still waiting is dashed in the hazard colour, as `.message[data-waiting]` is.
- `factory_dashboard/static/dashboard.css`: under `.thread-page`, from the existing tokens only. The plate header follows `.aside .plate`, the corner ticks `.aside::before`/`::after`, the stripe `--stripe`. Who wrote uses `.stamp.owner` and `.stamp.lead`'s colours. No status colour (good, warn, fail).

### Done when
- a ripe card's thread with a message since the review shows the plate above "This card's steps", its lines oldest first, each with its time, who and words, and a reply's drafts as links to their pages with their state
- with nothing since the review the plate shows only its header and "Nothing since the review: it waits for your sign-off."
- "Read the reply ↓" jumps to the lead's latest message
- a card without a review, or signed off, shows no plate
- no horizontal scroll at 390 px
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: ruff)
attempts: 3
tokens: 25062581
logs: .softfield/var/runs/20261211-010851/f382-02-since-the-review-plate
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
