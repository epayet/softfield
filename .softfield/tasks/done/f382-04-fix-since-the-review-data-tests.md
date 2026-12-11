---
id: f382-04-fix-since-the-review-data-tests
milestone: f382-on-a-planning-signoff-page-if
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_planning.py
finding: f180-how-does-one-mould-their-taste-C3763-3
tests_only: true
---

### Goal
Fix a checkpoint finding on f382-01-since-the-review-data's tests: Since-review tests miss wrong drafts and standing text

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f382-01-since-the-review-data.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f180-how-does-one-mould-their-taste-C3763-3, should-fix: in `tests/factory_dashboard/test_thread.py`, line 2984.

### Finding
f180-how-does-one-mould-their-taste-C3763-3: Since-review tests miss wrong drafts and standing text
> The tests check only empty lines and basic replan ordering. They do not verify the lead line's draft title/state/link, answer-only wording, waiting-owner dashed/waiting wording, exclusion of messages before the review, or that pre-review and signed-off cards give none. They also do not assert that a lead reply with no proposals is answer-only.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1108
gate_failures: []
tokens: 2821632
```
