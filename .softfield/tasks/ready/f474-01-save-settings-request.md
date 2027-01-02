---
id: f474-01-save-settings-request
milestone: f474-could-i-see-and-change-the
difficulty: 6
agent: lead
depends_on: []
files:
  - runner/settings.py
  - runner/setup.py
  - runner/requests.py
  - runner/switches.py
  - factory_dashboard/requests.py
  - factory_dashboard/queue.py
tests:
  - tests/runner/test_settings.py
  - tests/runner/test_setup.py
  - tests/runner/test_requests.py
  - tests/factory_dashboard/test_requests.py
  - tests/factory_dashboard/test_queue.py
---

### Goal
The runner takes a `save_settings` request that changes this computer's settings one by one, safely, and `runner/settings.py` gives every setting in plain words for both `softfield config` and a page.

### Context
ADR 69 (`.softfield/adr/69-the-settings-page-can-change-every-setting.md`) must be Accepted. Read D1 to D4 and D6 to D8 in `.softfield/cards/f474-could-i-see-and-change-the.md`: the settings, the request's value and the refusals are there, and under the owner's second comments what each row does in the code.
- `runner/settings.py` is `softfield config`; `machine_file` and `load_config` are in `runner/config.py`; `settings_finding`, `machine_config`, `toml_value` and the effort question (`_lead_answers`) in `runner/setup.py`.
- The request to follow is `save_memory`: `_save_memory` in `runner/requests.py`, its name in `runner/switches.py` (`_what` prints no value of it), `KINDS` in `factory_dashboard/requests.py`, its `Way` in `factory_dashboard/queue.py`. Unlike it, this one commits nothing, so it never waits for a clean main.
- `metrics.change_request` rewrites a stored request's value (`_turn_down` in `runner/requests.py` uses it).
- Each row's words and the lines under them are in `.softfield/cards/f474-mockup/settings.html` (those that depend on a value in its script's `sentences`).
- `tests/fixtures/softfield-machine.toml` is a full example with comments and a quoted agent id. Tests write their own copy and point `SOFTFIELD_CONFIG` at it.
- The dashboard has no login: which rows may change, and from where, is a security boundary. Write its tests first.

### Done when
- `settings.rows()` returns every setting of D1, each with its group, words, value, choices or box, path and whether only this computer may change it, and the line D2 gives it for each choice; the command prints from it
- the lines are D2's for each case: the local model or Claude writing the code, with Claude or the local model after two failures; somebody or nobody; 70% of the week gives "About 10% a day" and "up to 40%"
- a new first agent for `developer` or `last-attempt` keeps the agents listed after it, never the same one twice
- `softfield config` no longer says Claude's allowance is kept back: it has the page's words and lines for the week and the 5 hours
- setup's question and the page's rows say "Thinking effort", with `auto` for Claude Code's own choice; `--effort default` still works
- the notification address is its row's value, but in no result or console line (`softfield config` still says only on or off), and every address in a request's stored value, the old one and the new, reads `(hidden)` once it is applied or refused
- one request with several changes writes them all; every comment and every other line of the file is byte for byte the same
- setting an effort to none removes its line; setting one with no line adds it in its own agent's table, a quoted id included; the same for any other row whose line or table is missing
- each of these is refused with a plain reason and leaves the file's bytes unchanged: a path outside D1 (a harness, an agent's model, a rating), a value outside its choices, an agent the file doesn't declare, Copilot as a developer, the same agent twice, a role that needs somebody with nobody, `was` differing from the file, a database that isn't there, a folder whose parent isn't there, a notification address that is no web address, one bad change among good ones, a value not JSON or not shaped as in D3, a file that doesn't load
- a file whose line can't be edited alone (a list over several lines) is refused, saying to change it in the file
- a file that would stop loading after the change is put back as it was
- the file keeps its permissions, and a settings file that is a link stays one
- `POST /requests` answers 403 and stores nothing for a `save_settings` with a row kept to this computer when the client is another device; it takes it from loopback and from the server's own address; a value it can't read is refused the same way
- the Queue page shows the request on its way as "Settings", linking to `/settings`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
