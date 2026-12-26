# Milestone F204: A friend can install Softfield and use it on any project

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-26. Base: git tag `f204-publish-softfield-to-pypi-with-ci-start`. Report: [`.softfield/reviews/f204-publish-softfield-to-pypi-with-ci.md`](../reviews/f204-publish-softfield-to-pypi-with-ci.md).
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

**Expected outcome.** On a computer that has never seen Softfield, two commands install and configure it, `softfield init` sets up a project in any language, and the README says all of it.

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
- **D8: only `softfield service install` is presented as Linux only, and it needs systemd** (owner, 2026-12-24; it replaces "Linux and WSL2 only"). The README lists no untried systems. It keeps one instruction: on Windows, install and run it inside WSL2, since native Windows can't work (`fcntl`). Without `systemctl` the command writes nothing and says why.
- **D9: the dashboard has no login.** Whoever opens it can approve plans. `softfield service install --local` keeps it on this computer; the README says it plainly.
- **D10: no install script and nothing on GitHub** (owner, 2026-12-24; it replaces a script run on every push to main). The proof is the friend's own install, at sign-off.
- **D11: a new version is said, never installed by itself.** A bare `softfield`, and `softfield run` once a day, compare the installed commit with GitHub's (`git ls-remote`), in the terminal only. `softfield update` moves to it. It builds on the package's own install record and on `runner/claude_update.py`'s once-a-day pattern, and it replaces `softfield dashboard update`, which goes.
- **D12: `softfield config` shows, `softfield config edit` opens the file and checks it.** No command per setting: the file explains each line. It builds on `settings_finding` (`runner/setup.py`). The notifications' address is never shown.
- **D13: `softfield setup --again` asks again** (it changes D2, where setup never touched settings that exist): only on that flag, with the old file kept beside. It replaces the README's steps by hand.
- **D14: the thinking effort is an agent's setting,** `effort` under `[agents.<id>]`: low, medium, high, xhigh or max, for Claude Code's agents only. Left out, Claude Code chooses. It builds on `Agent`'s optional settings (`co_author`) and makes nothing removable.
- **D15: setup asks five things, not three** (owner, 2026-12-25; it changes D2 and D3): who leads (Opus or Sonnet), how hard it thinks, who writes the code (Sonnet, Opus or a local model), then the opinions and the copies. Enter everywhere gives the same settings as before. The lead takes `planner`, `review`, `lead-ticket`, `escalation` and `narrative`. `checkpoint` stays Sonnet's, then the lead's when a local model develops. `last-attempt` is the Claude developer's, or Sonnet then the local model when that one develops (ADR 58).
- **D16: setup also asks where new projects go** (owner, 2026-12-25; a sixth question, after D15's five): the folder for projects started from the dashboard, written as `[projects] root` and shown by `softfield config`. It builds on `projects_root` (`runner/config.py`, F122 D1, ADR 48 item 2), which stays the one rule and the question's default. It makes nothing removable: a file without the line keeps working.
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
| f204-10-only-the-service-needs-systemd | D8 in the README and in the command (the third replan below) | none |
| f204-11-init-says-claude-asks-for-a-folder | `init` announces Claude's question about its instructions folder (the fourth replan below) | 10 |
| f204-12-softfield-update | D11 (the fifth replan below) | 11 |
| f204-13-softfield-config | D12 | 12 |
| f204-14-setup-asks-again | D13 | 13 |
| f204-15-an-agents-thinking-effort | D14 (the follow-up below) | none |
| f204-16-setup-asks-who-leads | D15 | 15 |
| f204-17-setup-asks-where-new-projects-go | D16 (the second follow-up below) | 16 |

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

### Third replan of 2026-12-24: not "Linux only"
The owner, after f204-08 merged: "I don't believe we should say it's Linux only. […] Drop the limitations from readme and just say that one command is Linux only. And in fact it's systemd only?" f204-10 does it. What the code says (read, not run on another system):
- **`softfield service install` is systemd's:** it writes user units and calls `systemctl` (`runner/cli.py`, `runner/setup.py`). Without `systemctl` it writes both files, then stops on a traceback.
- **A Mac: nothing found that stops `setup`, `init`, `run` or `dashboard`.** `fcntl`, process groups and signals exist there; `runner/procs.py` skips `prctl` when it is missing and falls back from `/dev/shm` to `/tmp`; `factory_dashboard/machine.py` already reads macOS's start time. One loss: when the runner is killed outright (SIGKILL), the commands it had started may run on, since only Linux tells them.
- **Native Windows can't start any command:** `runner/cli.py` imports `runner/loop.py`, which imports `runner/stacks.py` and its `fcntl`; `runner/procs.py` calls `os.getuid` at import.
- **`softfield bench` with an OpenCode agent needs Linux 6.2+ too** (Landlock, `runner/sandbox.py`). The README doesn't name the command, so it says nothing of it.

### Fourth replan of 2026-12-24: the first install on another computer, a Mac
The owner, on a fresh install: Claude asked about "Adding a new directory", `/Users/mani/.local/share/uv/tools/softfield/lib/python3.13/site-packages/runner/instructions`: "is the path correct? […] does that matter?"
- **The path is right.** `uv tool install` gives each tool its own folder under `~/.local/share/uv/tools/`; `config.INSTRUCTIONS` is the `instructions` folder beside the installed code. `~/.local/share/softfield/live` is the author's setup only.
- **Where the question comes from:** `softfield init` and `softfield lead` start Claude with `--add-dir` on that folder (`claude_command`, `lead_command` in `runner/setup.py`). Claude Code asks to trust such a folder in a terminal session ([permissions](https://code.claude.com/docs/en/permissions)); the docs don't quote the wording. Jobs run with `claude -p`, which shows no such question.
- **What yes gives:** reading without a prompt; edits follow the session's permission mode ([CLI reference](https://code.claude.com/docs/en/cli-reference)). With no, the setup guide still reaches Claude (it is in the system prompt), but not the pages it points to.
- **The fix:** f204-11 has `init` announce it. Ruled out: dropping `--add-dir` (the guide needs those pages), and copying the instructions to a shorter path (a second copy goes stale, ADR 41 item 6).
- **What GitHub has now:** its main (373598ca) has `softfield setup` but not f204-07 (the workflow page in the package) nor f204-08 (the new README). An install made today needs `uv tool upgrade softfield` after the next sign-off.
- **f204-10 changed:** the README line "never installed on another computer" is no longer true.

### Fifth replan of 2026-12-24: new versions and settings after the setup
The owner: "how will they know if there's a new version available? how to update? how to change config post initial setup or seeing current config?"
- **Today:** nothing says a newer version exists. `uv tool upgrade softfield` updates (README, "Update and uninstall"). Settings are changed by editing `~/.config/softfield/factory.toml`, and no command shows them; `softfield setup` run again only checks the file.
- **`softfield dashboard update` is the author's only:** on an installed copy it says there is nothing to follow (`softfield_repo`, `runner/loop.py`).
- **What the installed copy knows:** `direct_url.json` holds the address and the commit it came from (`_version`, `runner/cli.py`). An editable install, the author's, has no such commit, so the check never runs there.
- **After an update, from the code, not tried on an installed copy:** a running runner sees its own `runner/` change and restarts between two jobs (`_runner_code`, `_new_code`), and the dashboard's server watches its folders (`serve`, `factory_dashboard/app.py`). Until it is tried, `softfield update` still says to restart both.
- **Ruled out:** updating by itself, as the runner does for Claude Code (F407): every sign-off is a new version, no install is tested before it goes out (D10), and agents run with the friend's rights. A desk item or a phone notification: with a new version at each sign-off it would nag. A settings page on the dashboard: it has no login (D9), and the file says which commands run. Changing one value by command: the file's comments explain it better.
- **Left out for now:** with only the services running, nobody reads the terminal, so the dashboard would have to say it, with an Update button.
- **GitHub's main** is still 373598ca (24 December, 11:20 UTC): f204-07 and f204-08 aren't on it yet.

### Follow-up of 2026-12-25: setup asks who leads, and how hard it thinks
The owner, on the built card: "it doesn't seem that on setup it asks what model to use as lead with what thinking effort and what model to use at dev".
- **Today:** setup's one question on models is "Who writes the code?": Claude alone (Sonnet, which the question doesn't say) or a local model. The lead is Opus, written in `runner/templates/factory.toml` without a word. `[roles]` in the settings file changes both.
- **The effort is set nowhere:** `run_claude` (`runner/claude.py`) passes `--model` and no effort. Claude Code then uses its own default, medium on Opus and Sonnet 5.5 and later, unless a level is saved for the model in Claude Code or set in `CLAUDE_CODE_EFFORT_LEVEL` ([model docs](https://code.claude.com/docs/en/model-config)).
- **Not checked:** the docs give `--effort` no restriction with `claude -p`, but don't say it works there either. The first job with an effort set will show it.
- **Costs here since 25 October** (API-equivalent, average per job): planner on Opus $1.40, review on Opus $1.45, lead tickets on Opus $2.91 (147) and on Sonnet $0.49 (290, mostly the easier ones). No planner job or review has run on Sonnet in that time, so its quality as a lead is unknown.
- **Ruled out:** offering Fable (no plan has it as its default, and it can bill usage credits; the settings file still takes it), an effort question for the developer (the file's `effort` line does it), and an effort per kind of job (two agents on one model do that, in the file).
- **The terminal sessions** (`softfield init`, `softfield lead`) keep the model and effort Claude Code opens with: `/model` and `/effort` change them there.
- **F363, "todo: thinking effort used and try new model"** (idea): this gives it the setting. Comparing efforts by results, and recording which effort a job ran with, stay there.

### Second follow-up of 2026-12-25: where new projects go
The owner: "i dont think the oplace where new projects go is confuigured or asked either?"
- **The setting exists, unseen:** `[projects] root` in the machine's file (F122, New project from the Projects page). `projects_root` (`runner/config.py`) reads it at each use; without it, the folder all live projects share, else `~/projects`. Setup doesn't ask, `runner/templates/factory.toml` has no such line, and neither `softfield config` nor the README mentions it.
- **Where it shows today:** only "Goes in" on the Projects page's Start a project panel, which can't change it.
- **What it doesn't touch:** `softfield init` sets up the folder it is run in.
- **Side effect today:** without the line, the place moves when a project is added in another folder. A written answer stays put.
- **Ruled out:** an editable "Goes in" on the page. The dashboard has no login (D9), and the page would then choose where on the disk the runner writes.

### Tried once by hand (2026-12-24, the dropped script, on the owner's computer in an empty home folder)
- **Worked, in this order:** `uv tool install` of a checkout, `softfield setup` by its flags, `softfield init --no-claude` on a project in shell on `master`, `softfield accept 0`, `softfield doctor`, `softfield create`, and a `softfield run --dry-run` that named the project's first ticket. `claude` was a stand-in, so no real job ran.
- **`uv tool install` fetches Python 3.13 by itself** when there is none (33 MB).
- **`uv tool upgrade softfield` moves a git install to the newest commit,** tried on a local `git+file://` address, naming no branch.

### Later
Worth it once more than one friend uses it: PyPI with trusted publishing on a version tag, numbered versions with a list of what changed, the new version and an Update button on the dashboard, the `softfield.*` rename, the full suite on GitHub, always-on services on a Mac. The reply of 2026-12-24 gives it as text to plant.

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
