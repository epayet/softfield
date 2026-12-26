---
id: f422-03-fix-logs-height-test-waits-for-lines
milestone: f422-there-is-some-layout-shifting-going
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_projects.py
tests:
  - tests/factory_dashboard/test_projects.py
finding: f422-there-is-some-layout-shifting-going-C1
---

### Goal
The logs box's height test measures the box only once the lines it is measuring are on screen.

### Context
- `test_the_logs_box_keeps_its_height_with_no_lines_one_or_fifty` in `tests/factory_dashboard/test_projects.py` measures straight after `page.clock.run_for`. The refresh's answer arrives later than that, so the "one line" and "50 lines" heights can be measured on the box's old content.
- Follow `test_the_logs_box_shows_new_lines_after_five_seconds` just above it: `expect(box.locator("pre")).to_contain_text(...)` waits for the lines.

### Done when
- the height with one line is measured after the box shows that line
- the height with 50 lines is measured after the box shows the last of them
- the other assertions stay as they are
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 377
gate_failures: []
tokens: 87135
```
