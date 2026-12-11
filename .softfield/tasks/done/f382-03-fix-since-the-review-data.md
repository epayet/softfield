---
id: f382-03-fix-since-the-review-data
milestone: f382-on-a-planning-signoff-page-if
difficulty: 3
depends_on: []
files:
- factory_dashboard/thread.py
tests:
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_planning.py
finding: f180-how-does-one-mould-their-taste-C3763-1
---

### Goal
Fix a checkpoint finding on f382-01-since-the-review-data: Since-review data mixes drafts across replies and the review boundary

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f382-01-since-the-review-data.md`. What it found is under Finding:
- f180-how-does-one-mould-their-taste-C3763-1, blocking: in `factory_dashboard/thread.py`, line 787.

### Finding
f180-how-does-one-mould-their-taste-C3763-1: Since-review data mixes drafts across replies and the review boundary
> `_lead_proposals_since` ignores `at` and assigns the latest thread-wide proposals to every lead line. `_since_stands` also evaluates every current strip proposal, including drafts from before the review. This breaks the Done requirement that an answer-only lead reply show answer-only words and that drafts be those brought by the lead reply after the review.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1363
gate_failures: []
tokens: 2714962
```
