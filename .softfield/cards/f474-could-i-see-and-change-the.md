# Milestone F474: A Settings page: see the config, and change the everyday settings from the web

> **State:** ready · **Origin:** owner
> Planted by the owner on 2026-12-28.

## Notes
Could I see and change the config from the web too?

## Expected outcome
A Settings page shows this computer's settings and the picked project's in plain words, and every one of them can change there. The usual ones are lists and boxes; both files can also be edited whole. What could start a program or move files changes only in a browser on this computer, the rest from a phone too.

## Done when
- Settings is in the menu and shows what `softfield config` shows, and which of the two files each part changes.
- Each row asks one question and has one list. A line under it says what the choice does, "nobody" included.
- Changing one or several settings and pressing Send once writes them at the runner's next pick, with every comment and every other line kept.
- Either file can be edited whole on this computer; one that wouldn't load is refused with the reason, and the file is as it was.
- What was sent shows at once as on its way.
- From a phone, nothing that starts a program or says where files go can change, whatever is sent.
- The notification address is shown whole, to copy, on a phone too; `softfield look page` prints `(hidden)` in its place.

## Plan (2026-12-28, revised 2026-12-29 and 2027-01-02)
A new page reads the settings through the functions `softfield config` uses. Lists and boxes change single settings through one request; "Edit the whole file" sends a file as text, for everything else. The runner writes, reads the file back and puts the old one back if it doesn't load. [ADR 69](../adr/69-the-settings-page-can-change-every-setting.md) says what may change from where.

### The owner's approval of 2027-01-02, with one change
"It's fine you can show the notification address too I'll need it to copy anyway. Don't mind the adr". So the page shows it, and ADR 69 item 4 has an "Amended by the owner" line in place of a new ADR.
- **From a phone too:** the ntfy app on the phone is where the address is typed (`docs/notifications-on-the-phone.md`, step 4: only the topic, the part after `ntfy.sh/`). The cost: anyone on the Wi-Fi can read it, then read the notifications and send false ones from anywhere. They hold the project and the kind of thing, never a title. The same page's "If the topic leaks" says how to change it.
- **Still kept out of:** results, notifications, `softfield config` (on or off, as today) and a settled request's stored value, since the database is copied to Dropbox and `runner/backup.py` leaves the settings file out for this address.
- **Hidden from agents' page reads:** `softfield look page` would print it to a planner job, which has the web and whose words are kept in the thread, the logs and the repo.
- **Two places that hold it:** a request not yet applied (until the next pick), and the review's pictures of `/settings`, which stay on this computer in `.softfield/var/shots/` (ignored by git). Not worth a mechanism.
- **The tickets are longer than ADR 73's four lines:** it was accepted on 2027-01-02, after they were written. They stay five, as the owner approved them.

### The owner's second comments of 2026-12-29: still unclear, otherwise fine for a first version
- **"Claude too, when it has room" is gone, not reworded.** Since ADR 66, Claude already writes code when its week has room: 15 points or more under the pace line, tries 1 and 2 go to `last-attempt`'s agents (`route_developer`, `runner/developer_job.py`; `claude_room`, `runner/waits.py`). A Claude agent second in `developer` is an older rule for the same wish, with its own `developer_five_hour_cap`. Both stay in the file, off the page.
- **"If Claude is out and nothing else can run" is gone too:** the local model is found in `developer` (`has_last_resort`, `runner/pick.py`; `route_developer`), so that list changed almost nothing. A second agent there still matters only if Claude refuses a try it had started.
- **The seconds that do something are rows of their own,** worded as when they act: harder lead tickets; the check when the first wrote some of the work; the check when Claude has run out.
- **The 70% was explained wrongly in the last reply:** lead tickets don't go last only past 70%. They do whenever the week is over today's pace line, 70% × (the share of the week gone + one day), so 10% at the reset, 40% after three days, 70% after six (`pace_line`, `lead_hold`, `runner/allowance.py`). In the week's last 10% (17 hours) only 100% counts. The 5-hour mark is a flat 75%.
- **Only Claude developing:** past either mark its developer tickets wait (`held_developers`, `runner/pick.py`), so the row's line says so.

### The owner's first comments of 2026-12-29, and what the code says (the rows are now as above)
- **"Then: nobody" was unclear, and First/Then was wrong for some jobs.** What the second agent is for, by job:
  - `developer`: no order. A Claude agent listed goes before the local model when no lead work waits and the 5-hour allowance is under `developer_five_hour_cap` (`_first_pick`, `_lead_first`, `runner/router.py`). Nobody else: the local model tries twice, then `last-attempt` takes the ticket.
  - `last-attempt`: Claude at its limit parks the ticket. The local model takes it only when nothing else can start (`last_resort`, `runner/developer_job.py`), and it is found in `developer` too, so with nobody second nothing changes while the local model writes code. The list also gives attempts 1 and 2 while Claude has room to spare (ADR 66).
  - `lead-ticket`: the second takes tickets above `lead_first_up_to`, and one the first failed (`_settle_or_step_up`, `runner/lead_job.py`). Nobody: the first takes all, and a failure blocks the ticket.
  - `checkpoint`: the second reads when the first's model wrote some of the code (`_reviewer`). Nobody: the first reads its own code too. At Claude's limit, `checkpoint-stand-in` (Copilot) reads in its place; with nobody there, the reading waits.
- **"Kept back … for planning, reviews and rescues" is out of date: nothing is kept back.** Since ADR 50 (2026-11-18) `reserve` only orders the work: it sets the week's pace line, 70% (1 − 0.3) over seven days, and past the line lead tickets go last; only 100% stops Claude (`runner/allowance.py`). The 5-hour mark is 75%. The Overview says it right (`MARK_LABEL`, `factory_dashboard/meters.py`); `softfield config` still has the old words.
- **Effort:** Claude Code calls it the effort level, set with `/effort`: low, medium, high, xhigh, max, and `auto` for its own choice ([Claude Code's docs](https://code.claude.com/docs/en/model-config)). The page says "Thinking effort".
- **"This project" is another file:** the rows above it change `~/.config/softfield/factory.toml`; that part is `.softfield/project.toml` in the picked project's repo.

### What the code does today (checked 2026-12-29)
- The project's keys win over this computer's (`read_tables`, `runner/config.py`). Both files are read again each round (`_project_configs`, `runner/cli.py`), so a change needs no restart, but the dashboard keeps the database it was started with (`create_app`), and a database that isn't there gives the runner no project at all.
- `runner/settings.py` is `softfield config` and `config edit`. The dashboard shows none of it.
- `[checks]` and `[shots]` are commands the runner runs; `harness`, `model`, `base_url`, `[metrics] db`, `[backup] dir` and `[projects] root` are programs, addresses and folders.
- `tomllib` only reads. `notify.setup` already edits this computer's file by line, keeping the rest.
- The dashboard writes no file: each change is an `owner_requests` row the runner applies. `save_memory` (F401, The Memory page could let me edit my own files) saves a file whole, commits a project's on main and puts it back if that fails.
- The dashboard listens on the Wi-Fi address (`--lan`), so a browser on this computer reaches it from that same address: the server can tell it from a phone.
- An empty `[notify] ntfy` is off (`machine_ntfy`).
- The live settings file wasn't readable from the planning job (it holds the notification address). The mock-up's values come from its versioned copy, `tests/fixtures/softfield-machine.toml`, with the changes ADR 32 and ADR 58 made to the roles; the jobs since 15 December fit them.

### Ruled out
- **A box for every key of both files:** agents, timeouts and check commands change rarely, and their comments explain them better. The whole file as text covers them.
- **A login:** a card of its own; ADR 69 item 2 does without.
- **`tomlkit`:** a dependency for one line edit that D4 proves safe by reading the result back.

## Decisions
- **D1. The rows** (`runner/settings.py` owns the list; each has a group, words, value, how it is changed, and whether only this computer may):
  - From any device, by list: `[roles]` `developer` and `last-attempt` (one row each, the first agent), `lead-ticket` and `checkpoint` (two rows each: the first agent, and the second or nobody), `checkpoint-stand-in` (one or nobody), `escalation`, `review` and `planner` (one Claude agent); `[claude]` `lead_first_up_to` (0 to 10), `reserve` and `five_hour_reserve` (shown as 1 − the value: 10% to 100% in steps of 5), `update`; each Claude agent's `effort` ("auto" is no line).
  - On this computer only, by box: `[local_model]` `base_url` and `model`, `[metrics] db`, `[backup]` `dir`, `keep` and `every_hours`, `[projects] root`, `[notify] ntfy`.

  Agents are only those the file declares: never a read-only one for `developer` or `last-attempt`, only Claude's for the lead's jobs, only a read-only one for `checkpoint-stand-in`, never the same one twice. A value in the file that isn't among the choices is added to them. A new first agent for `developer` or `last-attempt` keeps the agents listed after it, less itself; a Claude agent listed second in `developer` is named under its row ("the file also lists claude-sonnet here"). `lead-ticket` or `checkpoint` with more than two is shown, with "change it in the file". `developer_five_hour_cap` is only in the file.
- **D2. One question, one list, one line:** a row never holds two lists. The words say when that agent acts, and the line under it what the choice does. The words and lines are the mock-up's, from `settings.py`, and the line follows the list before anything is sent:
  - a row that may be nobody has two lines, with somebody and with nobody;
  - `developer`'s and `last-attempt`'s depend on whether each of the two is Claude's;
  - `reserve`'s has its example worked out from the value: v ÷ 7 a day, v × 4 ÷ 7 three days after the reset. `five_hour_reserve`'s repeats the value.
- **D3. Changed settings, one request:** kind `save_settings`, no subject, posted to the factory's own project (`queries._factory_project`, as Memory does). Value: `{"changes": [{"path": ["claude", "reserve"], "was": 0.3, "to": 0.2}, …]}`; `null` is "no line". A role is one change, its whole list, though two rows may show it. For `ntfy`, off is `""`. All are applied or none.
- **D4. The runner writes, and proves it:** refused when a path or value isn't in D1, or `was` isn't the file's value now. The edit is by line and keeps comments; the new text read back must equal the old data with only those keys changed. It is written beside the file and swapped in, with the file's permissions, through a link to the real file. Then `setup.settings_finding()`: if it isn't ok, the old bytes come back. A database that isn't there, or a folder whose parent isn't there, is refused. Result: `saved: <what changed, in words>`, or `not saved: <why>`.
- **D5. A file whole:** kind `save_settings_file`, subject `computer` or the project's name, value `{"text", "base"}` as `save_memory`'s. This computer's goes through D4's writing and check. A project's is posted to that project, waits for its main, must load (`load_config`, `project_shots`, `project_run`), keeps `[project] name` and `series` as they are, and is committed alone as project.md is.
- **D6. The address is shown on the page, and nowhere else:** whole, in its row and in the file's text, from any device (the editor is on this computer only). Once a request is applied or refused, every address in its stored value, one commented out too, reads `(hidden)`; a refused text opens again with the file's addresses back in those places, in order. An `ntfy` line that reads `(hidden)` is never saved. The address is in no result, console line or notification. On the page, the element that holds it carries `data-private`, and `softfield look page` prints `(hidden)` for such an element.
- **D7. Only this computer:** `POST /requests` answers 403 to a `save_settings_file`, or a `save_settings` with a row D1 keeps to this computer, unless the client's address is loopback or the server's own. It asks `runner/settings.py` which rows those are. One function in the dashboard says it, for the route and the page.
- **D8. One source for the words:** `settings.rows()` serves `softfield config` and the page; the command says only on or off for the notifications. The old wording in `_computer` goes, and setup's question says "Thinking effort" too.
- **D9. The page:** `/settings`, last in the menu, in the place Bench left (F440). This computer's file first, then the project's, each under its own heading with its path and what it is for. A changed row is marked, and one bar says how many changes and has Send. While a request is open its rows show the new value with the dashed edge, and everything on that file is off. A refusal shows its reason on top until the next save.
- **D10. Builds on, and makes removable:** builds on the owner's requests, `runner/settings.py`, `settings_finding` and Memory's editor, whose script moves to a file both pages use. No table, setting or dependency is added. `softfield config edit` stays for a computer with no dashboard running.

## Before and after
- `/settings`

Mock-up: [`.softfield/cards/f474-mockup/settings.html`](f474-mockup/settings.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | save-settings-request | lead | 6 | ADR 69 | D1–D4, D6–D8 |
| 02 | settings-page | lead | 4 | 01 | D2, D8, D9 |
| 03 | change-settings-on-the-page | developer | 4 | 02 | D1–D3, D7, D9 |
| 04 | save-a-settings-file-whole | lead | 5 | 01 | D5–D7 |
| 05 | edit-the-whole-file | lead | 4 | 03, 04 | D5–D7, D9, D10 |
