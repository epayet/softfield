---
id: f279-12-jobs-wait-only-at-the-limit
milestone: f279-i-would-like-to-be-able
agent: lead
difficulty: 4
depends_on: []
files:
  - runner/loop.py
tests:
  - tests/runner/test_loop.py
---

### Goal
The stored plan says of Claude's queued jobs what the runner really does: they go first unless Claude is at its real limit, and then they sit with the waiting rows, "until Claude's reset", while the sentence and its first fact name the window that sets the order.

### Context
Read `.softfield/cards/f279-i-would-like-to-be-able.md` ("After the build", D10 and D11) and the Proposed side of `.softfield/cards/f279-mockup/queue-fixes.html`.
- `def _project_plan` in `runner/loop.py` words a job held by Claude's windows `WOULD_PARK` from `dispatch.plan` with `_pick_windows`, which counts the 5-hour window's 75% mark. ADR 50 items 3 and 4 (`.softfield/adr/50-the-line-never-idles-for-the-pace.md`): only the real limit (`_held_at_the_limit` in `runner/waits.py`) stops Claude's jobs. On 30 Nov at 17:06 the plan said all ten jobs "would park … over its cap of 75%", and showed a ticket as next, while the planner job on F279 was running.
- A job held at the real limit goes in group `waits` (D10), its waits "waits for Claude's reset, <when>"; any other job keeps group `jobs` and no wait.
- `def _sentence` and `def _claude_reading`: past the 5-hour window's mark the sentence reads "Past Claude's 5-hour mark: developers first, the lead when nothing else can", and the first fact is that window's reading ("5-hour window 79% used, past its 75% mark; resets 21:10"); over the week's pace, as today. Today the fact is always the week's, which read "5% used" beside an "Over pace" sentence.
- `runner/**` is protected: tests first.

### Done when
- 5-hour window at 79% (mark 75%), week under its pace: every queued job has no wait and group `jobs`, the picked line is the first job, the sentence names the 5-hour mark and the first fact is the 5-hour window's reading
- the week at 100%: each queued Claude job is in group `waits`, "waits for Claude's reset, <when>", and the sentence reads "Claude at its limit until <when>: developers only"
- over the week's pace, under the 5-hour mark: the sentence and the first fact read as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
