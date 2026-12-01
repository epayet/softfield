---
id: f279-15-belt-off-the-queue
milestone: f279-i-would-like-to-be-able
difficulty: 2
depends_on: [f279-12-jobs-wait-only-at-the-limit]
files:
  - factory_dashboard/queue.py
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
---

### Goal
`/queue` loses the "Next on the belt" drawing and its key, and the Waits column says it holds jobs as well as tickets, as the Proposed side of the mock-up draws it.

### Context
Read `.softfield/cards/f279-i-would-like-to-be-able.md` (D11, D13) and build the Proposed side of `.softfield/cards/f279-mockup/queue-fixes.html`.
- Remove the `svg.conveyor` and `#q-belt-key` from `factory_dashboard/templates/queue.html`, `belt` and `BELT` from `factory_dashboard/queue.py`, and the `.queue-page .conveyor` and `.belt-key` rules from `factory_dashboard/static/dashboard.css`.
- With f279-12, a job held at Claude's limit comes in the waiting rows: the Waits head reads "N, by what they wait for", and N counts jobs and tickets; a job's fold reads its wait ("waits for Claude's reset, Mon 16:00") with its count.
- Nothing else on the page changes.

### Done when
- `/queue` has no belt and no belt key; the rows start under the readouts
- a stored plan with a job held at Claude's limit shows it in a Waits fold with its wait, not under Jobs
- the Waits head counts jobs and tickets
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1126
gate_failures: []
tokens: 1737302
```
