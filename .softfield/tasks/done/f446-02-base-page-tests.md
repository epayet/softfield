---
id: f446-02-base-page-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 12000                     # a move counts its lines twice: removed and added
depends_on: [f446-01-tests-named-after-scripts]
commands: [cp, sed -i]
files:
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_notify.py
  - tests/factory_dashboard/test_dashboard.py
  - tests/factory_dashboard/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
  - AGENTS.md
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_notify.py
  - tests/factory_dashboard/test_dashboard.py
  - tests/factory_dashboard/test_card.py
---

### Goal
The tests of the page frame, the notifications and the look leave `tests/factory_dashboard/test_app.py` for files named after what they test; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8) and ADR 68, `.softfield/adr/68-a-test-file-may-be-named-after-a-pages-script.md`.

First the setting, which the check can read since f446-01 (D9): in `[checks.layouts]` of `.softfield/project.toml`, `tests/factory_dashboard` gets a list of four pairs: `factory_dashboard` with `.py`, `factory_dashboard/static` with `.js` and with `.css`, `factory_dashboard/templates` with `.html`. `tests/runner` stays. Item 5 of `AGENTS.md` says the rule in one short sentence.

Then the moves, from `tests/factory_dashboard/test_app.py`, by section:
- To `tests/factory_dashboard/test_base.py` (`factory_dashboard/templates/base.html`): the tabs, the picker, the sub-menu, the brand and the logo; the new-version tag and its note, and hidden tabs that stop polling (their script is in that template); the pause sign's browser tests, the four slots, every page in one row, how long the computer has been on, the job's plate; the theme switch; Back to top and Bottom.
- To `tests/factory_dashboard/test_notify.py` (`factory_dashboard/static/notify.js`): the sections "notifications", "service worker path" and "notification bar", and the hidden tab's look for notifications.
- To `tests/factory_dashboard/test_dashboard.py` (`factory_dashboard/static/dashboard.css`): the tokens and their contrast, the plate panels, the button set, the square parts, templates that use tokens and never raw colours.
- To `tests/factory_dashboard/test_card.py`: the section "f85-02: Before and after on the card's page", whose code is `def shots_panel` in `factory_dashboard/card.py`.
- Staying: the app refuses to write, vendored files and third-party hosts, serving and its hosts, what the top bar says in each state (`factory_status`, `factory_wide_status` in `factory_dashboard/app.py`), `ago`, and the checks that walk every page (`hx-target`, escaped markup).
- Helpers and fixtures: D4. `booted` and `three_tries` are used on both sides.
- D6, then D7: `.softfield/developer.md` names this file for the notifications' script.

### Done when
- the `layout` check passes on Softfield's own tree with the four pairs, the three new test files included
- each test named above is in its new file, none renamed or edited beyond imports and patch targets
- `uv run pytest --collect-only -q tests/factory_dashboard` counts the same number of tests before and after
- `tests/factory_dashboard/test_app.py` is under 4,000 lines and off `over_limit`, and no other file is over
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
