---
id: f204-17-setup-asks-where-new-projects-go
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 3
depends_on: [f204-16-setup-asks-who-leads]
files:
  - runner/setup.py
  - runner/cli.py
  - runner/config.py
  - runner/settings.py
  - runner/templates/factory.toml
  - README.md
tests:
  - tests/runner/test_setup.py
  - tests/runner/test_settings.py
---

### Goal
`softfield setup` asks which folder gets the projects started from the dashboard, and the settings file and `softfield config` show it.

### Context
Read D16 and "Second follow-up of 2026-12-25" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- The setting exists already: `[projects] root`, read by `projects_root` in `runner/config.py` each time it is needed. Nothing writes it or shows it, so nobody knows of it.
- The backup folder's question is the example to follow, in `machine_answers`, `machine_settings`, `present_answers` and `write_again` (`runner/setup.py`), `_setup` and the flags (`runner/cli.py`), and `_computer` (`runner/settings.py`).
- `projects_root` stays the one rule for the folder: the question's default and what `softfield config` shows both come from it.
- It is only for projects started from the dashboard's Projects page: `softfield init` uses the folder it is run in.

### Done when
- setup's last question asks which folder gets the projects started from the dashboard, and says that `softfield init` uses the folder it is run in instead
- its default is the folder used today: `~/projects` on a new computer, and with `softfield setup --again` the present setting, or the folder found without one
- the answer is written as `[projects] root` in the settings file, with a comment in plain words; a relative path is written whole and `~` is kept, as for the copies' folder
- setup doesn't make the folder: the first project started does, as today
- the flag `--projects <folder>` answers it; with no terminal and no flag the default is taken, so today's commands keep working; an empty folder is refused
- `softfield setup --again` keeps any other line the old file had under `[projects]`, or lists it among the values not carried over
- setup ends by saying where those projects go
- `softfield config` shows that folder, whether or not the settings file has the line
- a settings file without `[projects]` works exactly as today
- README: the question's row in the "Install" table with how to change it later, the count of questions, and the folder in "Make it yours"; every other text that counts the questions is corrected
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
