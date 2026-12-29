---
id: f440-24-fix-project-page-plates-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_projects.py
tests:
- tests/factory_dashboard/test_projects.py
finding: f440-let-s-find-opportunities-to-reduce-C4965-4
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-09-project-page-plates's tests: Project milestone and run tests check broad presence rather than exact content

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-09-project-page-plates.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4965-4, should-fix: in `tests/factory_dashboard/test_projects.py`, line 256.

### Finding
f440-let-s-find-opportunities-to-reduce-C4965-4: Project milestone and run tests check broad presence rather than exact content
> test_milestones_shows_ten_latest_with_short_key_title_status checks only F1/F2/F3 order and two text strings, without asserting exactly ten rows, every row's short key/title/status, links, or that no All milestones link appears at ten or fewer. test_milestones_shows_all_link_when_more_than_ten does not verify only ten rows are rendered. test_runs_shows_short_time_or_running only counts the generic text “ended” and checks two links; it does not verify the actual short end format, a running row, or the absence of an ended run from run output. test_project_with_no_runs_says_so is a valid no-data check, but the positive run test does not check content.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 5739
gate_failures: ['lint']
tokens: 4872651
```
