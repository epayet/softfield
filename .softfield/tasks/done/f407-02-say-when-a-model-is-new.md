---
id: f407-02-say-when-a-model-is-new
milestone: f407-there-s-a-new-model-for
difficulty: 3
depends_on: []
agent: lead
files:
  - runner/session.py
  - runner/review_job.py
  - runner/waits.py
  - runner/metrics.py
  - runner/notify.py
  - tests/runner/test_session.py
  - tests/runner/test_metrics.py
  - tests/runner/test_notify.py
tests:
  - tests/runner/test_session.py
  - tests/runner/test_metrics.py
  - tests/runner/test_notify.py
---

### Goal
The first time a Claude agent runs on a model it never ran on, the owner is told once: a line in the run's report and one phone notification (F407 D4).

### Context
- `jobs.model` holds the exact model each job ran on, written by `metrics.finish_job`. Claude jobs finish in three places: the shared job path in `runner/session.py`, `runner/review_job.py` and `fresh_reading` in `runner/waits.py`. All three call one function.
- "New" means: the agent has earlier jobs with a model, in any project, and none of them on this one. The model it names as "was" is the one of the agent's latest earlier job. An agent's very first job says nothing.
- Two projects' runs can finish their first job on it together: claim the telling with `metrics.once` (name `new-model:<agent>:<model>`).
- The words, in the report and the notification: "claude-sonnet now runs on claude-sonnet-5-6 (was claude-sonnet-5-5)". The notification goes through `_notify` in `runner/session.py`, with its words in `runner/notify.py` beside `built_message`, and opens the Overview. It names a model and no project content, so ADR 31 item 1 holds; like `built_message`, it tells rather than asks.
- It is best effort: a failure here never fails the job (`_record` in `runner/session.py`).
- Test-first: write the failing tests before the code.

### Done when
- an agent's first job on a new model adds the line to the run's report and sends one notification; its next jobs on it add nothing
- a job that started on the old model and ends after the new one was told says nothing, and neither does the next job on the new one
- an agent's very first job, and a job whose model isn't known, say nothing
- a review's and a probe's new model are told the same way
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
