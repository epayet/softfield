---
id: f204-14-setup-asks-again
milestone: f204-publish-softfield-to-pypi-with-ci
agent: lead
difficulty: 4
depends_on: [f204-13-softfield-config]
files:
  - runner/setup.py
  - runner/cli.py
  - README.md
  - tests/runner/test_setup.py
tests:
  - tests/runner/test_setup.py
---

### Goal
`softfield setup --again` asks the questions again on a computer already set up, for example to add a local model, and keeps the old settings file beside the new one.

### Context
Read D13 and "Fifth replan of 2026-12-24" in `.softfield/cards/f204-publish-softfield-to-pypi-with-ci.md`.
- Today the README says to move the file away, run `softfield setup`, then copy your own lines back. This does the same, without the traps.
- `_setup` in `runner/cli.py` and `machine_answers`, `machine_settings` and `write_machine` in `runner/setup.py` do the first setup. `write_machine` never writes over a file: keep that, by moving the old one first.
- `[notify]` (written by `softfield notify setup`) isn't in the template: lost, the phone goes silent with no word.
- `test_a_machine_file_already_there_is_checked_and_never_changed` in `tests/runner/test_setup.py` stays true without `--again`.

### Done when
- `softfield setup --again` asks who writes the code and where the copies go, each with the present answer as its default, and takes the same flags as the first time
- your opinions page is kept as it is, and not asked about when it exists
- the old file stays in the same folder under a dated name that never replaces another, and its path is said
- every table of the old file that the new one lacks is carried over, `[notify]` and agents of your own among them; the old local model's agent isn't, when the answer drops it
- a value you had changed in a table both have (a reserve, a role) isn't carried over: each is listed with the old and the new value, so you can put it back with `softfield config edit`
- the new file loads, or nothing changes: stopped, refused or failed at any point, the old file is back in its place
- `softfield setup` alone, on a computer already set up, still changes nothing, and names `--again`
- with no settings yet, `--again` is a first setup
- README, "Install": the table and the text above it say `softfield setup --again` in place of moving the file by hand
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
