---
id: f204-07-clean-install-proof
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 5
depends_on: [f204-03-softfield-setup, f204-04-guide-in-the-project, f204-05-which-softfield]
files:
  - scripts/clean-install.sh
  - .github/workflows/clean-install.yml
  - .softfield/protected-paths.txt
  - pyproject.toml
  - tests/runner/test_config.py
tests:
  - tests/runner/test_config.py
commands: [sh scripts/clean-install.sh, uv build]
---

### Goal
One script proves that Softfield installs and takes a project on a computer that has never seen it, and GitHub runs it on every push to main.

### Context
Read D1 and D10 and "What was found" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`. The worked example for the package's contents: `test_the_package_ships_what_it_injects` in `tests/runner/test_config.py`.
- The script works in a temporary home folder (`HOME`, `XDG_*` and uv's tool folders in it; uv's cache may stay the real one) and never touches the real settings, database or tools. **Check that first, before it installs anything.**
- No Claude there: a small stand-in `claude` on its PATH answers `auth status`. The script never starts a real job.
- The project it sets up isn't in Python: shell checks on a `master` branch, as f121-05's test project in `tests/runner/test_gates.py`.
- `docs/workflow.md` is cited by the lead's instructions and by every ticket, and jobs are given the `docs` folder beside `runner/`: the package doesn't ship it (hatch's `force-include`).
- The workflow has `permissions: contents: read`, no secret, and no action but GitHub's own `actions/checkout`; uv comes from `pipx install uv`. This job can't run it on GitHub: say in the card's doc that the first push proves it.

### Done when
- `sh scripts/clean-install.sh` passes from a clean checkout: install with `uv tool install`, `softfield setup` by its flags, `softfield init --no-claude`, ADR 00 accepted, `softfield doctor`, `softfield create`, and `softfield run --dry-run` naming the project
- it stops at the first step that fails, says which, exits non-zero, and removes its temporary folder either way
- the installed package has `docs/workflow.md`, every file of `runner/templates/` and `runner/instructions/`, and the dashboard's templates and static files
- the card's doc says, under "Built", whether `uv tool install` fetched Python 3.13 by itself and whether `uv tool upgrade softfield` moves a git install to the newest commit (tried on a local git address)
- the workflow runs the script on a push to main and by hand; a test checks that it does, with read-only permissions and no secret
- `.github/**` and `scripts/clean-install.sh` are protected paths, with their reason
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: check-all failed; the work is on task/f204-07-clean-install-proof
```
