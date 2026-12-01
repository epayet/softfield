---
id: f279-13-pre-review-in-the-plan
milestone: f279-i-would-like-to-be-able
agent: lead
difficulty: 3
depends_on: [f279-12-jobs-wait-only-at-the-limit]
files:
  - runner/loop.py
  - runner/dispatch.py
tests:
  - tests/runner/test_loop.py
---

### Goal
While Claude is at its real limit, the milestone Copilot would pre-review is a row of the stored plan, a job in group `jobs` that "goes when nothing else can start", not only a "Next:" fact.

### Context
Read `.softfield/cards/f279-i-would-like-to-be-able.md` (D12) and `.softfield/adr/51-copilot-pre-reviews-while-claude-is-out.md`.
- `def factory_plan` in `runner/loop.py` asks each project's `pre_review` (`pre_review_pick` in `runner/review_job.py`) only when no line goes, and names it in the "Next:" fact alone. So the page never lists it.
- Add one `dispatch.PlanLine` per project whose `pre_review()` names a milestone: kind `pre-review`, subject the milestone's key, `who` None, group `jobs`, reason "Copilot reads it while Claude is out", waits "goes when nothing else can start" when another line goes, None when it is the pick. It sits after that project's other jobs.
- Whether the runner starts it is F315's (Copilot's pre-review never starts under softfield run), not this ticket's.
- `runner/**` is protected: tests first.

### Done when
- Claude at its limit, a review due on F300 with no pre-review passed, nothing else that can go: the plan has a `pre-review` line for F300 in group `jobs`, and it is the pick
- the same with a developer ticket that can go: the pre-review line is still listed, with "goes when nothing else can start", and the ticket is the pick
- Claude under its limit: no pre-review line
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
