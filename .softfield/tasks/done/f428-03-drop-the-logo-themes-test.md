---
id: f428-03-drop-the-logo-themes-test
milestone: f428-clean-ups-from-reviews-5
area: factory
difficulty: 1
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_base.py
tests:
  - tests/factory_dashboard/test_base.py
---

### Goal
Remove `test_the_logo_themes_differ`, which repeats what `test_the_logo_follows_the_theme_tokens` checks.

### Context
Decision D3 in `.softfield/cards/f428-clean-ups-from-reviews-5.md`. Both tests are in `tests/factory_dashboard/test_base.py`, a long file: go to them by name, one follows the other.
- `test_the_logo_follows_the_theme_tokens` stays as it is: in each theme it compares the crate, the sprout and the word "Soft" to that theme's exact colours.
- **Remove only that one test: every other test and helper stays.**

### Done when
- `test_the_logo_themes_differ` is gone, and nothing else in the file changes
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 450
gate_failures: []
tokens: 134644
```
