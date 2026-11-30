---
id: f312-01-plain-subjects
milestone: f312-looking-at-how-commits-are-made
difficulty: 3
depends_on: []
files:
  - runner/owner.py
  - runner/requests.py
  - runner/planner_job.py
  - runner/review_job.py
  - runner/milestone.py
  - runner/setup.py
  - docs/workflow.md
tests:
  - tests/runner/test_owner.py
  - tests/runner/test_requests.py
  - tests/runner/test_planner.py
  - tests/runner/test_milestone.py
  - tests/runner/test_setup.py
agent: lead
area: factory
---

## Goal
The runner's bookkeeping subjects are short and plain: short upper-case card keys, and no "by the owner", "by the lead", "(by Claude)" or "standing in for Claude".

## Context
Read D1 in `.softfield/cards/f312-looking-at-how-commits-are-made.md`.
- `runner/owner.py`: the sign-off subject upper-cases the full key (`F124-PAUSE-ONE-PROJECT-FROM-THE-PROJECTS`); use the short key, `F124 signed off`. The ADR decision: `ADR 55 accepted` / `rejected`.
- `runner/requests.py`: planted, removed, rejected, plan approved, merged, fast lane, reserve, the board's order and `QUEUED_LAST` all drop ", by the owner" / "by the owner".
- `runner/planner_job.py`: "named by the lead" → `F311 named`; "merged into F267 by the lead" → `F310 merged into F267`; "planner …: drafts (by Claude)" → `planner F312 drafts`.
- `runner/review_job.py`: the stand-in checkpoint's subject is `checkpoint after <tickets> (by copilot-auto)` and its report note drops "standing in for Claude"; the review round's subject is `review F305 round 1`.
- Readers of old subjects must accept both forms, since history is never rewritten: `ACCEPTED_00` in `runner/setup.py` and `_last_round` in `runner/milestone.py`.
- Tests asserting the old subjects change with it; say which in the commit message.
- `docs/workflow.md`, "Who made each commit": one line on the subject rules.

## Done when
- signing off `f124-pause-one-project-from-the-projects` commits `F124 signed off`; accepting ADR 55 commits `ADR 55 accepted`
- a plant commits `F312 planted`, an approval `F305 plan approved`, a naming `F311 named`, a merge `F310 merged into F267`; no runner subject contains "by the owner", "by the lead", "(by Claude)" or "standing in for"
- a stand-in checkpoint commits `checkpoint after … (by copilot-auto)`
- a repo whose ADR 0 was accepted under the old subject still passes setup's check, and so does one with the new; a review restarted after an old-subject round still finds where it left off
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
