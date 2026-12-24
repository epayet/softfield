---
id: f204-06-service-on-this-computer-only
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/setup.py
  - runner/cli.py
  - tests/runner/test_setup.py
tests:
  - tests/runner/test_setup.py
---

### Goal
Someone on a shared network can keep the always-on dashboard on their own computer.

### Context
Read D9 in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`, then `UNITS` and `install_units` in `runner/setup.py` and the `service` command in `runner/cli.py`. The dashboard's service always runs `dashboard --lan`, and the dashboard has no login: whoever opens it can approve plans.

### Done when
- `softfield service install --local` writes a dashboard service without `--lan`, which listens on this computer only
- `softfield service install` writes the same files as today
- after writing, the command says in one line who can open the dashboard: this computer only, or anyone on the same network, with no password
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
