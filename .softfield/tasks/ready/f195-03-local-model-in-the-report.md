---
id: f195-03-local-model-in-the-report
milestone: f195-i-ve-reduced-the-context-window
difficulty: 3
depends_on: [f195-01-local-model-speed, f195-04-slow-attempt-stops]
agent: lead
files:
  - runner/report.py
tests:
  - tests/runner/test_report.py
---

### Goal
`softfield report` has a local-model section, by project and week: pass rate, the jobs' reading and writing speeds, D1's readings, attempts stopped with no edit and stopped as slow, peak context against the cap.

### Context
Read "What f350-01 showed" and D5 in `.softfield/cards/f195-i-ve-reduced-the-context-window.md`, then `runner/report.py`. The jobs' speeds come from the `read_per_s` and `write_per_s` columns f195-04 adds; D1's readings from the `local_readings` f195-01 keeps. A stop is a job whose `note` is `STOP_NO_EDIT` or `STOP_SLOW` in `runner/local_model.py`.

### Done when
- the section's numbers match a small fixture of jobs and readings, each assertion an exact number
- no speed is worked out from a job's tokens over its duration; a job with no speeds counts in no speed
- a week with two caps gets a row for each, so 97,536 and 130,304 don't mix
- a project with no local jobs has no section
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
