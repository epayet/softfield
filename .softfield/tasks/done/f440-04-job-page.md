---
id: f440-04-job-page
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: [f440-01-short-times]
files:
  - factory_dashboard/templates/job.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_jobs.py
---

### Goal
A job's page shows its numbers as readouts and its checks as a line of stations, and draws no panel that has nothing in it.

### Context
The picture to build is Proposed under "/jobs/4681" in `.softfield/cards/f440-mockup/say-it-once.html`: write the checks as its `<ol class="stations">`. Read D8 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `.readouts` and `.readout` are in `factory_dashboard/static/dashboard.css`; `factory_dashboard/templates/_partials/running.html` uses them. `.stations` exists there too, for a project's setup: give the job's list a class of its own.
- F390 adds a live box to this page. If it is there, leave it where it is.

### Done when
- "What" and "Time and tokens" are one panel, headed by the role and attempt: the outcome's pill, the agent, start and end, the routing reason when there is one
- its readouts are Minutes, Tokens read, Cached, Written, Cost, Steps, Requests and Refused; one with no value isn't drawn, and a job with none of them has no readouts
- peak context keeps its meter, and the edits in a row without a test keep their words
- each check is a station with its name and "pass" or "fail" in words, in order, its lamp green or red; its seconds show when they are 1 or more, and its log's path is its hover title
- a job with no checks has no Checks panel, and one with no session or log has no Session panel
- no panel heading has a caption that lists its fields
- at 390 px wide the stations wrap and the page doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1735
gate_failures: []
tokens: 4624102
```
