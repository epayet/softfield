---
id: f204-10-only-the-service-needs-systemd
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 2
depends_on: []
files:
  - README.md
  - runner/cli.py
  - tests/runner/test_setup.py
tests:
  - tests/runner/test_setup.py
---

### Goal
The README stops presenting Softfield as Linux only: one command, `softfield service install`, needs Linux with systemd, and it says so itself where there is none.

### Context
Read D8 and "Third replan of 2026-12-24" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`: the owner's words, and what the code needs from the system.
- The command is the `service` branch of `main` in `runner/cli.py`. Without `systemctl` it writes both unit files, then stops on a `FileNotFoundError` traceback.
- `test_service_install_says_who_can_open_the_dashboard` in `tests/runner/test_setup.py` fakes `subprocess.run`: it must also pass on a computer with no `systemctl`.
- Native Windows does fail, at the import of `fcntl` (`runner/stacks.py`), so the README keeps one instruction for it. It is a how-to, not a list of what was never tried.

### Done when
- with no `systemctl` on the PATH, `softfield service install` (with or without `--local`) writes nothing, exits 1, and says in plain words that it needs Linux with systemd and that `softfield run` and `softfield dashboard` in two terminals do the same work
- with `systemctl`, it does what it does today
- the command's lines in `softfield --help` say it needs Linux with systemd
- README, "What you need": no "Linux" requirement, and nothing on a Mac or WSL2 being untried; one line says that on Windows you install and run it inside WSL2
- README, "Always on (optional)": opens by saying that this one command needs Linux with systemd, and that anywhere else you keep `softfield run` and `softfield dashboard` open in two terminals
- README, "Known gaps": the "Services need systemd" line is gone, since "Always on" says it
- README, "Status" and "Known gaps": no longer say "on Linux" nor "never installed on another computer"; they say that a first install on another computer, a Mac, was started on 24 December 2026, and that no job is known to have run there yet
- the README claims no more than that for a Mac, and nothing for WSL2
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
