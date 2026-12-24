---
id: f204-07-clean-install-proof
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 1
depends_on: [f204-09-plant-tests-wait-for-the-answer]
files:
  - pyproject.toml
  - tests/runner/test_config.py
tests:
  - tests/runner/test_config.py
commands: [uv build]
---

### Goal
An installed Softfield has `docs/workflow.md`, the page its instructions and every ticket cite.

### Context
This ticket was a clean install script run by GitHub. The owner dropped both (2026-12-24, "Second replan" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`); only this packaging fix is left, under the old name. Don't bring back the script, the GitHub workflow or their protected paths.
- **The gap:** the wheel takes `runner` and `factory_dashboard` only, while jobs are given `config.HOME / "docs"` (`runner/claude.py`), the folder beside `runner`.
- **The fix, already tried:** a `[tool.hatch.build.targets.wheel.force-include]` table in `pyproject.toml` that maps `docs/workflow.md` to itself. No other page of `docs/`.
- The test goes beside `test_the_package_ships_what_it_injects` in `tests/runner/test_config.py`.

### Done when
- the wheel that `uv build` makes contains `docs/workflow.md`
- a test checks that `pyproject.toml` ships that file and that the file exists
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: check-all failed; the work is on task/f204-07-clean-install-proof
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
