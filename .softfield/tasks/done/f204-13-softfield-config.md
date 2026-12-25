---
id: f204-13-softfield-config
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 4
depends_on: [f204-12-softfield-update]
files:
  - runner/settings.py
  - runner/cli.py
  - README.md
  - tests/runner/test_settings.py
  - tests/runner/test_cli.py
tests:
  - tests/runner/test_settings.py
  - tests/runner/test_cli.py
---

### Goal
`softfield config` shows this computer's settings in plain words and where each one lives; `softfield config edit` opens them and checks them afterwards.

### Context
Read D12 and "Fifth replan of 2026-12-24" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- The machine's file is `machine_file()` in `runner/config.py`, and a project's `.softfield/project.toml` goes over it table by table (`read_tables`). The opinions' overrides are `author_override`, one for each file of `runner/instructions/author/`.
- `settings_finding` in `runner/setup.py` says whether the machine's file is one a project can run on: use it, don't write a second check.
- `[notify] ntfy` is a secret: whoever has the topic reads the notifications. Show "on" or "off", never the address.
- `runner/templates/factory.toml` has the plain words for each setting.

### Done when
- `softfield config` works from any folder and shows: the settings file's path and whether it loads; who does each kind of job, in order, with each agent's program and model; the local model's name and address, when there is one; Claude's two reserves; the database; the copies' folder, how many stay and how often; notifications on or off
- for each opinions file it says whether yours or the author's applies, and the path to write your own
- inside a project it adds the paths of `.softfield/project.toml` and `.softfield/project.md`, and lists the machine's settings that project replaces, with their values there
- a setting left out of the file is shown with the default the factory uses
- the notifications' address never appears
- a file that doesn't load: it says what is wrong and where the file is, with no traceback, and exits 1
- no file yet: it sends to `softfield setup` and exits 1
- `softfield config edit` opens the machine's file in `$VISUAL`, else `$EDITOR` (which may hold arguments); with neither, it prints the path and says to open it in any editor
- after the editor closes, it says that the file loads and that the factory uses it from its next start, or what is wrong with it, exiting 1; it never undoes what was typed
- `softfield setup` on a computer already set up names `softfield config`, and the bare `softfield` guide lists it
- README, "Make it yours" opens with the two commands
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
