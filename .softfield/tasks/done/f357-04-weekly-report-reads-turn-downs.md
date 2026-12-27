---
id: f357-04-weekly-report-reads-turn-downs
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 3
depends_on: [f357-03-reviews-read-your-answers, f180-08-weekly-report-suggests]
agent: lead
files:
  - runner/prompts.py
  - runner/review_job.py
  - runner/planner_job.py
  - tests/runner/test_prompts.py
  - tests/runner/test_review_job.py
  - tests/runner/test_planner.py
tests:
  - tests/runner/test_prompts.py
  - tests/runner/test_review_job.py
  - tests/runner/test_planner.py
---

### Goal
Stretch: the weekly report reads the week's turned-down ideas, so a pattern in the owner's reasons can become a Remember line they keep or drop.

### Context
Read `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md` (Plan, D4, D7) and `.softfield/cards/f180-how-does-one-mould-their-taste.md` (D1, D5).
- The report's brief is `REPORT` in `runner/prompts.py`, filled by `def report_prompt`; `def run_report` in `runner/planner_job.py` calls it. The worked example is the owner's dropped memory lines (F435): `def dropped_lines` and `DROPPED_REPEATED` in `runner/prompts.py`, passed in by `run_report`, tested by `test_the_report_job_reads_every_projects_drops` in `tests/runner/test_planner.py`.
- The answers are read in `runner/review_job.py`, by `idea_answers` (f357-03): one project, its last 20, planted ones too. The report wants the turned-down ones only, of every project, asked (`created` in `owner_requests`) in the report's week. Share the reading of a request; don't copy it.
- An idea's id (`f1/2`) is unique in one project only: read project by project, and name the project on each line.
- `runner/planner_job.py` can import `runner/review_job.py` at its top: nothing leads back.
- Ask for at most one Remember line from them, only when two or more reasons say the same thing; none otherwise.

### Done when
- the report's prompt lists the week's turned-down ideas of every project, each with its project and its reason, and asks for a Remember line only for a repeated reason
- an idea turned down in another week, or planted after all since, isn't listed; two projects' ideas with the same id both are
- with none that week, the prompt says nothing about them
- `idea_answers` still gives a review what it did
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
