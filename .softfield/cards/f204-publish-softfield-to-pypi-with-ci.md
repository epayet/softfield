# Milestone F204: A friend can install Softfield and use it on any project

> **State:** ready · **Area:** factory · **Fast lane:** yes
> From the owner's terminal session of 2026-11-02.

## Notes
"I eventually want softfield to be a published package with ideally some CI to publish new versions."

Groundwork done on 2026-11-02: the instructions ship in the package, and a clean install finds them. `softfield` was free on PyPI that day. Open:
- A GitHub Action on a version tag: run the checks, publish with trusted publishing (no stored password).
- Whether the suite passes off this machine: it has never been tried.
- Numbered versions, and `doctor` saying when a newer one exists (the owner's question of 2026-10-27 on F127).
- The top-level names `runner` and `factory_dashboard` are too generic for a public package: `softfield.runner` and so on. It's the one rename to reopen, here only.
- `docs/workflow.md` is cited by tickets and isn't in the package.
- The author's opinions (`runner/instructions/author/`) ship as an example; when others use it, whether they move to `~/.config/softfield/`.

## Plan (lead, 2026-12-24)
The owner, 2026-12-23: "I want to be able to get my friend to install softfield in his computer": a good README, any type of project, a simple command to install, easy to configure.

**Expected outcome.** On a Linux computer (or Windows with WSL2) that has never seen Softfield, two commands install and configure it, `softfield init` sets up a project in any language, and the README says all of it.

**Done when.**
- an installed copy has `docs/workflow.md`, which its instructions cite (f204-07)
- a machine with Claude and no local model runs developer tickets, and waits at a usage limit without losing an attempt (f204-02)
- at sign-off, the friend installs it on their computer from the README alone, sets up one project of theirs, and its first card is planned

**The road, in order.** Most of it was planned already on other cards:
| Step | Where |
|---|---|
| Any language, any main branch | F121, Projects on any main branch, in any language (six tickets, ready) |
| A README for newcomers, and what Softfield is | F255 and F332 (one ticket each, ready) |
| Another computer: its own models, one setup command | this card |
| PyPI, numbered versions | later, see "Later" |

This card's tickets depend on the others', so the runner takes those early when this card moves up.

### Decisions
- **D1: install from GitHub, not PyPI:** `uv tool install git+https://github.com/epayet/softfield`. The repo is public (F203), and its main moves on GitHub at sign-offs (ADR 42), after the gates. uv gives a tool its own environment, so the generic names `runner` and `factory_dashboard` collide with nothing.
- **D2: one command configures the machine, `softfield setup`.** It checks what is installed (git and its identity, uv, Claude Code and its login; OpenCode, a local model and Docker as optional), asks at most three questions, and writes `~/.config/softfield/factory.toml` from a packaged template. It never changes a machine file that exists: it checks it and says what is missing. Every question has a flag, so a script can run it.
- **D3: the three questions.** Who develops (Claude alone, or a local model found on this machine, then Claude); whose opinions to start from (a short neutral page of your own, the default, or the author's); where the database's copies go (`~/Dropbox/…` when `~/Dropbox` exists, else a folder under `~/.local/share/software-factory/`, said to be on the same disk).
- **D4: two shapes of machine.** *Claude alone:* `developer`, `last-attempt` and `checkpoint` go to Sonnet, the rest to Opus. *Local first:* the local model develops, Sonnet takes the last attempt (ADR 58). Both load with `load_config`; `[local_model]` may be missing when no agent is local.
- **D5: a refused attempt never counts, on any machine** (ADR 14 item 10, ADR 15 item 12): with no other developer to take it, the ticket waits for the reset.
- **D6: the local model is the machine's choice.** OpenCode's provider settings take the model names from the machine's agents and the address from `[local_model] base_url`; the packaged list stays as the base.
- **D7: a language guide may live in the project,** `.softfield/stacks/<name>.md`, read before the package's `runner/instructions/stacks/<name>.md`: someone who installed the package can't write into it.
- **D8: Linux and WSL2 only.** Native Windows can't work (`fcntl`), a Mac was never tried (services are systemd's). The README says so.
- **D9: the dashboard has no login.** Whoever opens it can approve plans. `softfield service install --local` keeps it on this computer; the README says it plainly.
- **D10: no install script and nothing on GitHub** (owner, 2026-12-24; it replaces a script run on every push to main). The proof is the friend's own install, at sign-off.
- **Builds on:** `runner/config.py`, `runner/setup.py`, `runner/templates/`, `notify.setup` (the worked example for writing the machine file). **Makes removable:** the "known gaps" F255 writes in the README, and bootstrap's "only Python with uv" lines; f204-08 and f204-04 remove them.

### Tickets (all the lead's: `runner/` is protected)
| Ticket | What | Waits for |
|---|---|---|
| f204-01-any-local-model | D6 | none |
| f204-02-claude-alone-develops | D4, D5 | none |
| f204-03-softfield-setup | D2, D3, D4 | 01, 02 |
| f204-04-guide-in-the-project | D7 | f121-05, f121-06 |
| f204-05-which-softfield | the version a bare `softfield` prints | none |
| f204-06-service-on-this-computer-only | D9 | none |
| f204-07-clean-install-proof | only `docs/workflow.md` in the package (the name is from before the second replan) | 09 |
| f204-08-readme-for-a-friend | D1, D8, D9 in the README | 03, 06, 07, f332-01 |
| f204-09-plant-tests-wait-for-the-answer | four dashboard tests that fail now and then (the replan below) | none |

### Replan of 2026-12-24: f204-07 blocked by a test that isn't its own
- **What happened:** f204-07's work was finished ($2.00, Opus). Its `check-all` had 5418 tests pass and one fail: `test_pressing_ask_fast_lane_sends_lane_true` in `tests/factory_dashboard/test_thread.py`. The branch changes nothing of the dashboard. The same tests passed on main straight after, so the runner took the failure for the ticket's own and blocked it.
- **The cause, from the code:** `ideaOnItsWay` (`factory_dashboard/static/idea.js`) marks the plate at the press, before the server answers. The test sees the mark and reads the database at once: 0 plants stored, 1 expected. Three neighbours read the same way: `test_pressing_build_fast_lane_sends_lane_true` and `test_edit_first_with_lane_sends_edited_words` in that file, and `test_pressing_plant_turns_the_plate_on_its_way_at_once_and_posts_it` in `tests/factory_dashboard/test_sheet.py`. The page itself is right.
- **The fix:** f204-09 makes the four wait for the answer, and f204-07 waits for it. (What f204-07 does changed in the second replan, below.)
- **Not covered elsewhere:** f380-06 makes the same lane tests' assertions stricter but says nothing of the wait; bug-49 is about two timing tests of the runner's.
- **Ruled out:** Try again as it was (it starts from main and pays for the work twice), and folding the test fix into f204-07 (two concepts, and the test fix is useful alone).

### Second replan of 2026-12-24: no install script, nothing on GitHub
The owner: "I don't think a clean install script that we test on GitHub is worth it."
- **Dropped:** `scripts/clean-install.sh` (201 lines), its GitHub workflow, their tests and their protected paths. They stay in git only, in commit 0e159961e, on the branch blocked/f204-07-clean-install-proof once the replan is applied.
- **Kept from that work:** `docs/workflow.md` in the package, a real gap on an installed copy (f204-07, now difficulty 1), and what the run found, just below.
- **The cost:** a later change that breaks installing shows only when someone installs or upgrades.

### Tried once by hand (2026-12-24, the dropped script, on the owner's computer in an empty home folder)
- **Worked, in this order:** `uv tool install` of a checkout, `softfield setup` by its flags, `softfield init --no-claude` on a project in shell on `master`, `softfield accept 0`, `softfield doctor`, `softfield create`, and a `softfield run --dry-run` that named the project's first ticket. `claude` was a stand-in, so no real job ran.
- **`uv tool install` fetches Python 3.13 by itself** when there is none (33 MB).
- **`uv tool upgrade softfield` moves a git install to the newest commit,** tried on a local `git+file://` address, naming no branch.

### Later
Worth it once more than one friend uses it: PyPI with trusted publishing on a version tag, numbered versions and `doctor` saying when a newer one exists, the `softfield.*` rename, the full suite on GitHub, a Mac. The reply of 2026-12-24 gives it as text to plant.

### What was found (2026-12-24)
- **No machine file, no project:** `load_config` (`runner/config.py`) reads `data["local_model"]` and `data["claude"]` without a default, so on a fresh machine `softfield doctor` stops on a missing key. The only example is `tests/fixtures/softfield-machine.toml`, which the package doesn't ship.
- **Claude alone loses tickets at a limit:** in `_develop` (`runner/developer_job.py`), a refusal with no other agent left returns the refused run as the attempt's result; `run_task` then judges it "changed no file". Three refusals use up the ticket's three attempts. This machine never sees it: local never refuses.
- **Claude can develop:** 55 Sonnet attempts as a developer here, 48 passed, about $0.43 each (API-equivalent).
- **The local model's name is fixed** in `runner/templates/opencode.json`: another model in LM Studio isn't declared to OpenCode.
- **`docs/workflow.md`** is cited by `lead.md` and every ticket, and jobs get `config.HOME / "docs"` (`runner/claude.py`): a package install has no such folder.
- **`runner/instructions/author/owner.md`** goes to every lead job and holds this machine's facts (CPU temperature, LM Studio settings). `~/.config/softfield/owner.md` replaces it whole (ADR 41 item 4).
- **f121-06 is partly out of date:** it names `runner/templates/CLAUDE.md`, gone since ADR 41, and offers to copy guides into the project, where ADR 41 item 2 now injects them. Its pre-flight passes. A guide missing from the package would fail `doctor` on a friend's machine, hence D7.
- **uv** ([tools](https://docs.astral.sh/uv/concepts/tools/), [guide](https://docs.astral.sh/uv/guides/tools/)) documents installing from a git address; neither page says `uv tool upgrade` moves such a tool to the newest commit, nor that the install fetches Python 3.13 by itself. Both were tried since: see "Tried once by hand".
- **`claude auth status`** exits 0 when logged in, 1 when not ([CLI reference](https://code.claude.com/docs/en/cli-reference)).
- **No ADR:** ADR 30 item 3 (the machine file), ADR 41 items 4 and 6 (own opinions, install from GitHub) and ADR 58 decided the rules; this builds what they assume.
