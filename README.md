# Softfield

Softfield aims to let one person run a software factory on their own computer: you decide what
gets built, agents build it, and a program with no AI in it decides what reaches main.

**In one line:** other tools sell capable coding agents, and increasingly a supervisor for them.
Softfield is the management layer: mechanical gates, routing measured on your own work, and an
owner who governs, with any agent underneath.

- **A program accepts the work, not a model:** the checks run before anything is merged.
- **Routing measured on your own work:** you decide which model takes which attempt, from results.
- **The process improves itself:** lessons from reviews become checks and instructions.
- **The owner holds the authority:** you approve plans, order the work and sign it off.

More in [What Softfield is](docs/what-softfield-is.md).

**Status:** this is one person's factory, used every day on Linux. It has never been installed
on another computer. You are welcome to try it, and to expect some rough edges: see
[Known gaps](#known-gaps).

## How it works

1. **Plant** an idea on the dashboard, as a card.
2. The lead **plans** it with you; you approve the plan.
3. The plan becomes **tickets**, small and each with its own acceptance criteria.
4. **Developers** build them, one at a time, tests included.
5. The **runner** merges only what passes the checks. You **sign off** the finished result.

More in [docs/how-it-works.md](docs/how-it-works.md). Why it is built this way:
[ADR 30](.softfield/adr/30-many-projects-one-factory.md).

## What you need

- **Linux.** Windows with WSL2 has not been tried. Native Windows can't work, and a Mac was
  never tried.
- **git**, with your name and email set, for the commits.
- **Python 3.13** and **[uv](https://docs.astral.sh/uv/)**.
- **[Claude Code](https://code.claude.com/docs)**, logged in. The lead is always Claude, so the
  factory uses your Claude allowance.
- Optional: **[OpenCode](https://opencode.ai)** and a model served by
  **[LM Studio](https://lmstudio.ai)**, so a local model writes code and saves your allowance.
- Optional: **Docker** with Compose, to run your projects from the dashboard.

## Install

```sh
uv tool install git+https://github.com/epayet/softfield
softfield setup
```

If your shell doesn't find `softfield`, run `uv tool update-shell` and open a new one.

`softfield setup` checks what is installed, asks three questions (who writes the code, whose
opinions the lead starts from, where the database's copies go) and writes this computer's
settings in `~/.config/softfield/factory.toml`. It never changes a settings file that is already
there.

## Your first project

Go to the project's folder, or to an empty one for a new project:

```sh
softfield init      # writes the factory's files in .softfield/, commits them, then opens Claude
softfield doctor    # says what the project still needs before it can join
softfield create    # adds it to the factory, once doctor passes
softfield run       # the factory starts working
```

The Claude session that `softfield init` opens does the setup with you. It asks for your idea (or
reads the existing code), drafts the first decisions for your yes, sets up the checks and writes
the first card. It can run `doctor` and `create` for you. It doesn't build your idea: the factory
does, from the card.

To follow and steer it, open the dashboard in another terminal:

```sh
softfield dashboard        # on this computer
softfield dashboard --lan  # on your home network, so your phone can open it
```

**The dashboard has no password.** With `--lan`, anyone on the same network can open it and
approve plans.

A project's commits land on its main branch. For an existing repo, that is the branch you are on
when you run `softfield init`, and your changes must be committed first. Any language can work:
the checks are your own commands. Python with uv needs the least setting up.

## Every day

Run the commands marked "in a project's folder" from inside one of your projects.

| To | Do |
|---|---|
| See where things are | `softfield` alone: whether a runner runs, the projects in order, the commands |
| Run the factory | `softfield run`, from any folder: every project, in the order of the Projects page |
| Run one project only | `softfield run --here`, in its folder |
| See what would run next | `softfield run --dry-run` |
| Stop it | **Ctrl-C**. Idle, it writes each project's report; mid-job, it stops at once and the next start recovers the job |
| Stop it gently | **Pause after this job** on the dashboard, or `softfield pause` in a project's folder |
| Let it go on | **Resume** on the dashboard, or `softfield resume` in a project's folder |
| Open the dashboard | `softfield dashboard --lan`, then the address it prints, on the phone too (it opens on `/projects`) |
| Talk to the lead in a terminal | `softfield lead`: a Claude session that knows the factory. A plain `claude` stays plain |
| Get notifications on your phone | `softfield notify setup`, then [these steps](docs/notifications-on-the-phone.md) |
| Sign off a milestone | On the dashboard, or `softfield signoff <key>` in its project's folder |
| Remove a project | `softfield forget <name>`: off the Projects page and the runner's list; its folder stays |
| Put a project first | The Projects page: move the projects, then **Send new order**; the runner takes it at its next pick |
| Plan and steer | Each project's Planning desk and Board, from the Projects page |

`softfield --help` lists every command, and `softfield --version` says which one you run (please
give it when you report a problem).

## Make it yours

The paths below are defaults that you can change.

- **This computer:** `~/.config/softfield/factory.toml` says who does each job, how much of
  Claude's allowance to keep for yourself, and where the database and its copies go. The file
  explains each line. The `SOFTFIELD_CONFIG` variable points at another file.
- **A project:** `.softfield/project.toml` holds its checks, limits and timeouts, and
  `.softfield/project.md` its own rules.
- **The opinions:** the package ships its author's, in `runner/instructions/author/`, as a
  starting point. A file of the same name in `~/.config/softfield/` replaces it whole:
  - `~/.config/softfield/owner.md`: how to work with you. `softfield setup` writes a short
    neutral one if you choose your own.
  - `~/.config/softfield/engineering.md`: your taste in code. Until you write it, the author's
    applies.
  - `~/.config/softfield/known-range.md`: what the developers can manage.

## Always on (optional)

```sh
softfield service install                                    # systemd user units, with your PATH
systemctl --user enable --now softfield-runner softfield-dashboard
journalctl --user -u softfield-runner -f                     # what the runner says
systemctl --user stop softfield-runner                       # its Ctrl-C
loginctl enable-linger $USER                                 # keep them up while logged out
```

The dashboard service listens on your home network. `softfield service install --local` keeps it
on this computer.

## Where things live

| What | Where |
|---|---|
| A project's tickets, cards, ADRs, planning, reviews, reports | its `.softfield/` (run logs in `.softfield/var/`, not in git) |
| A project's checks, caps and timeouts | its `.softfield/project.toml` |
| A project's own rules (taste, languages, code) | its `.softfield/project.md` |
| What the developers may not touch | its `.softfield/protected-paths.txt` |
| This computer's agents, roles, Claude's reserves, backup | `~/.config/softfield/factory.toml`, written by `softfield setup` |
| Every project's runs, jobs, requests and threads | by default `~/.local/share/software-factory/factory-metrics.sqlite` (`[metrics] db`) |
| The copies of that database | the folder chosen in `softfield setup` (`[backup] dir`), for example `~/Dropbox/software-factory-backups` |
| What the factory tells its agents ([ADR 41](.softfield/adr/41-the-factory-is-optional.md)) | Softfield's `runner/instructions/` |

## How Softfield updates itself

**Installed from GitHub,** as above: `uv tool upgrade softfield` is meant to bring the newer
code. It has not been tried on a second computer.

**The author's setup** is different, to work on Softfield and run it at once. `softfield` runs
from `~/.local/share/softfield/live`, a second checkout of this repo's `main`. When `main` moves
(a merged ticket, an approved plan, a terminal session's commit), the runner moves `live` to it at
its next pick and restarts on the new code; the dashboard reloads by itself. A merge that changes
`pyproject.toml` or `uv.lock` reinstalls first. Jobs never work in `live`, so a bad branch can't
break the running factory. With the runner off, `softfield dashboard update` does the same move by
hand.

## Known gaps

- **Never proven on a clean computer.** Some step may be missing from this page.
- **`docs/` is not in the installed package.** The factory's instructions and `softfield doctor`
  point at pages there, such as the workflow and the phone's steps. Read them on GitHub. A job on
  an installed copy can't open them.
- **Pictures for reviews** need Playwright and its browser, which the install doesn't include.
  A project with pages gets its reviews without them.
- **Services need systemd.** Without it, keep `softfield run` and `softfield dashboard` open in
  two terminals.

## Working on Softfield

Start with [`AGENTS.md`](AGENTS.md): the code and test rules, for anyone, with any agent or none.
You don't need to run the factory to work here, but do the [Install](#install) steps once: the
checks read the settings `softfield setup` writes, and the commit hook calls the installed
`softfield`.

```sh
git clone https://github.com/epayet/softfield && cd softfield
uv sync
uv run playwright install chromium webkit   # once, for the browser tests
git config core.hooksPath .softfield/hooks  # commits run the checks
uv run softfield check-all                  # ruff, mypy, the layout rule, the full suite
uv run pytest tests/runner                  # or one folder
```

The full suite takes about 5 minutes on the author's computer, on 16 workers. `uv run softfield`
runs this work tree's code; plain `softfield` runs the installed one. While a runner is running on
this clone, work in a worktree (`git worktree add ../softfield-mine -b my-branch main`): the runner
checks task branches out in the main folder.

How it works: [docs/how-it-works.md](docs/how-it-works.md) and [docs/workflow.md](docs/workflow.md).
Tickets: [runner/instructions/task-format.md](runner/instructions/task-format.md). The lead's craft:
[runner/instructions/lead.md](runner/instructions/lead.md).

## Licence

MIT: see [LICENSE](LICENSE).
