---
id: f382-05-fix-since-the-review-data
milestone: f382-on-a-planning-signoff-page-if
agent: lead
difficulty: 3
depends_on: []
files:
- factory_dashboard/thread.py
tests:
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_planning.py
finding: f180-how-does-one-mould-their-taste-C3768-2
---

### Goal
Fix a checkpoint finding on f382-03-fix-since-the-review-data: Proposal loading still discards drafts belonging to earlier lead replies

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f382-03-fix-since-the-review-data.md`. What it found is under Finding:
- f180-how-does-one-mould-their-taste-C3768-2, blocking: in `factory_dashboard/thread.py`, line 273.

### Finding
f180-how-does-one-mould-their-taste-C3768-2: Proposal loading still discards drafts belonging to earlier lead replies
> Goal: "Fix a checkpoint finding on f382-01-since-the-review-data: Since-review data mixes drafts across replies and the review boundary" / Done: "what each finding describes no longer holds, and a test shows it". `_proposals` takes proposals only from the latest lead message and assigns that message ID, so `_lead_proposals_since` cannot associate proposals with every lead reply. Drafts from earlier replies disappear, while answer-only lines may receive the wrong thread-wide state.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
