---
id: f180-10-remembered-lines-link-back
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: [f180-06-memory-page]
files:
  - factory_dashboard/memory.py
  - factory_dashboard/templates/memory.html
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
On the Memory page, each line under a file's `## Remembered` heading is drawn in the `--memory` colour, and its "from F290's review" links to that card's page.

### Context
Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D7; the picture is the owner.md text in the Proposed of `.softfield/cards/f180-mockup/memory.html`. The page is `factory_dashboard/memory.py` with `factory_dashboard/templates/memory.html` (f180-06). A card's page is `/milestones/<full key>`. A source with no card (the backfill, a report) gets no link.

### Done when
- a remembered line from F290's review links to `/milestones/f290-runner-loop-py-is-6-500`, and one from the backfill has no link
- the text above `## Remembered` is drawn as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: BLOCKED: needs-file
attempts: 2
tokens: 13757032
logs: .softfield/var/runs/20261209-180516/f180-10-remembered-lines-link-back
```
