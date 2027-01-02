# Softfield

Softfield aims to let one person run a software factory on their own computer: you decide what
gets built, agents build it, and a program with no AI in it decides what reaches main.

## Start

```sh
uv tool install git+https://github.com/epayet/softfield
softfield setup        # a few questions, then this computer's settings

cd my-project          # a repo you have, or an empty folder
softfield init         # Claude opens and sets the project up with you
softfield create       # adds it to the factory, if Claude hasn't already

softfield run          # the factory works; leave it open
softfield dashboard    # in another terminal: plan, approve and follow
```

You need [git, uv and a Claude subscription with Claude Code](#what-you-need). On Windows, do it
all inside WSL2.

**Know this first:** the agents run commands on your computer with your rights, and the dashboard
has no password.

Afterwards, `softfield` alone says where things are, and `softfield --help` lists every command.
Each step is explained in [Install](#install) and [Your first project](#your-first-project).

## What makes it different

- **You stay in control.** You approve every plan, unless you plant an idea to be built without
  asking. You order the work and sign off the result, from your phone on your home network if you
  like. A program runs the checks before each merge, and no model can talk its way past it.
- **You see it before it is built.** A change to a page comes with a mock-up, today beside
  proposed. A big decision is written down as a short record (an ADR) and waits for your yes.
- **It learns your taste.** Your preferences are plain text files that the jobs read. As you work,
  the lead suggests new lines; you keep, change or drop each one.
- **It improves itself, and your projects.** Each review looks for lessons, and they become checks
  and instructions for the next jobs. You accept the changes to how it works. Softfield is built by
  its own factory.
- **Local first.** Your projects, plans and decisions are files in git on your computer. A new
  project starts there and stays there until you give it a remote. Only what the agents read goes
  to the models you chose.
- **One subscription goes a long way.** A Claude subscription is enough. Add a model running on
  your own computer and it writes the code first, which saves your allowance for planning and
  reviews.
- **You choose the agents.** Claude leads; you set which model writes the code, takes the last
  attempt or checks the work. Every attempt's result is recorded, so you choose from your own
  numbers.

More in [What Softfield is](docs/what-softfield-is.md).

## What it looks like

The dashboard, on Softfield's own project.

**The Overview:** what needs you, what is being worked on now, and what comes next.

![The Overview page: a "Needs you" panel, the ticket the lead is working on now, and the queue of tickets next in line](docs/pictures/overview.png)

**The Board:** every idea as a card, from seed to signed off. You choose the order.

![The Board page: the job running now, then cards in five columns named Seed, Sprouting, Planted, Ripe and Harvested](docs/pictures/board.png)

**Planning, on a phone:** you write what you want, and the lead answers point by point.

<img src="docs/pictures/planning-phone.png" width="390" alt="A planning thread on a phone: the owner asks for the menu in another order, and the lead answers with a short summary and the first of three points">

**Built with it:** Softfield itself. From late September to 26 December 2026, its factory finished
more than 250 cards, and a model running on the author's own computer wrote about 400 of its merged
tickets.

## Status

This is one person's factory, used every day. A first install on another computer, a
Mac, was started on 24 December 2026, and no job is known to have run there yet. You are welcome
to [try it](#start), and to expect some rough edges: see [Known gaps](#known-gaps).

## How it works

1. **Plant** an idea on the dashboard, as a card.
2. The lead **plans** it with you; you approve the plan.
3. The plan becomes **tickets**, small and each with its own acceptance criteria.
4. **Developers** build them, one at a time, tests included.
5. The **runner** merges only what passes the checks. You **sign off** the finished result.

More in [docs/how-it-works.md](docs/how-it-works.md). Why it is built this way:
[ADR 30](.softfield/adr/30-many-projects-one-factory.md).

## What you need

- **On Windows**, install and run Softfield inside WSL2: native Windows can't work.
- **[git](https://git-scm.com)**, with your name and email set, for the commits.
- **[uv](https://docs.astral.sh/uv/)**. It fetches the Python that Softfield needs by itself.
- **A Claude subscription**, with **[Claude Code](https://code.claude.com/docs)** installed and
  logged in. The lead is always Claude, so the factory uses your Claude allowance.
- Optional: a **local model**, served by **[LM Studio](https://lmstudio.ai)**. It writes the code
  first, and Claude takes over when it fails, which saves your allowance. Without one, Claude writes
  all the code: that uses more of your allowance, and at a usage limit the factory waits for the
  reset. The program it works in, **[OpenCode](https://opencode.ai)** or **[pi](https://pi.dev)**,
  comes with Softfield: `softfield setup` installs both, with a Node of their own, in
  `~/.local/share/softfield/tools` (about 1 GB). Copies of your own are never touched.
- Optional: **[Docker](https://docs.docker.com)** with Compose, to run your projects from the
  dashboard.

Your project can be in **any language**, as long as its linter and its tests run from the
command line: the checks are your own commands. Python with uv needs the least setting up.

**Before you install, know this:**

- **The agents run commands on your computer with your rights.** They can read and change what
  you can.
- **The dashboard has no password.** Anyone who can open it can approve plans. On a network you
  share with others, don't use `--lan`, and install the [services](#always-on-optional) with
  `softfield service install --local`.

## Install

The commands are under [Start](#start). Run `softfield init` in your project's folder, or in an
empty one for a new project.

If your shell doesn't find `softfield`, run `uv tool update-shell` and open a new one.

**`softfield setup`** checks what is installed and asks six questions. It then writes this
computer's settings. Run again, it changes nothing in a settings file that is already there. To
answer anew, for example to add a local model, run `softfield setup --again`: it keeps the old file
beside the new one under a dated name, carries over the tables of your own, and lists any value you
had changed that it didn't keep.

| It asks | To change it later |
|---|---|
| Who leads (plans, reviews, does the hardest tickets): Claude Opus (the default) or Claude Sonnet | `softfield setup --again`, or `[roles]` in `~/.config/softfield/factory.toml` |
| How hard the lead thinks: Claude Code's own choice (the default), or low to max; more effort uses more of your allowance | `softfield setup --again`, or `effort` under the lead's `[agents.…]` in `~/.config/softfield/factory.toml`; it applies to all that agent does |
| Who writes the code: Claude Sonnet (the default), Claude Opus, or a local model found on this computer, then Claude | `softfield setup --again`, or `[roles]`, `[agents]` and `[local_model]` in `~/.config/softfield/factory.toml` |
| Which program runs a local model, OpenCode (the default) or pi, and how hard the model thinks | `harness` (`opencode` or `pi`) and `effort` (`off`, `low`, `medium`, `high` or `xhigh`, as far as the model has them) under the model's `[agents.…]` in `~/.config/softfield/factory.toml` |
| Whose opinions on working with you the lead starts from: a short page of your own (the default), or the author's | `~/.config/softfield/owner.md`: edit it, or delete it to get the author's |
| Which folder gets the copies of the factory's database | `softfield setup --again`, or `[backup] dir` in `~/.config/softfield/factory.toml` |
| Which folder gets the projects started from the dashboard's Projects page (`~/projects` by default); `softfield init` uses the folder you run it in instead | `softfield setup --again`, or `[projects] root` in `~/.config/softfield/factory.toml` |

## Your first project

`softfield init` writes the factory's files in `.softfield/`, commits them, then opens Claude.
When that session has set the project up, finish in the same folder:

```sh
softfield doctor    # says what the project still needs before it can join
softfield create    # adds it to the factory, once doctor passes
softfield run       # the factory starts working
```

The Claude session that `softfield init` opens does the setup with you. It asks for your idea (or
reads the existing code), drafts the first decisions for your yes, sets up the checks and writes
the first card. It can run `doctor` and `create` for you. It doesn't build your idea: the factory
does, from the card.

Claude may first ask to add a folder outside your project: answer yes, as it holds Softfield's own
instructions, inside uv's own tools folder, which is where `uv tool install` puts Softfield.

To follow and steer it, open the dashboard in another terminal:

```sh
softfield dashboard        # on this computer
softfield dashboard --lan  # on your home network, so your phone can open it
```

With `--lan`, anyone on the same network can open it and approve plans.

A project's commits land on its main branch. For an existing repo, that is the branch you are on
when you run `softfield init`, and your changes must be committed first. `init` says which branch
it is. On one not named `main` or `master` it asks first, and Enter means no: nothing is written,
so check your main branch out and run it again. `softfield init --main <branch>` answers without
the question (needed without a terminal); it must name the branch you are on.

## Every day

Run the commands marked "in a project's folder" from inside one of your projects.

| To | Do |
|---|---|
| See where things are | `softfield` alone: whether a runner runs, the projects in order, the commands |
| Run the factory | `softfield run`, from any folder: every project, in the order of the Projects page |
| Run one project only | `softfield run --here`, in its folder |
| See what would run next | `softfield run --dry-run` |
| Stop it | **Ctrl-C**. Idle, it writes each project's report; mid-job, it stops at once and the next start recovers the job |
| Pause it | ⏸ on the dashboard, or `softfield pause` in a project's folder: the job in hand stops, its work kept |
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

```sh
softfield config        # your settings in plain words, and where each one lives
softfield config edit   # opens this computer's file in your editor, then checks it
```

The paths below are defaults that you can change.

- **This computer:** `~/.config/softfield/factory.toml` says who does each job, how much of
  Claude's allowance to keep for yourself, how long a local model's try may take
  (`[timeouts] developer`), where the database and its copies go, and which folder gets
  the projects started from the dashboard (`[projects] root`). The file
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

This one command, `softfield service install`, needs Linux with systemd. Anywhere else, keep
`softfield run` and `softfield dashboard` open in two terminals.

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

## Update and uninstall

**A new version** is said in the terminal: a bare `softfield` says it after its version line, and
`softfield run` once a day. Nothing installs itself. To look, git asks GitHub for the newest
commit (`git ls-remote`); it sends nothing about you or your projects.

**To update** an install from GitHub:

```sh
softfield update                                              # moves to the newest commit
systemctl --user restart softfield-runner softfield-dashboard # only if you installed the services
```

Without the services, stop `softfield run` and `softfield dashboard` and start them again.

**To uninstall:**

```sh
# the first two lines only if you installed the services
systemctl --user disable --now softfield-runner softfield-dashboard
rm ~/.config/systemd/user/softfield-runner.service ~/.config/systemd/user/softfield-dashboard.service
uv tool uninstall softfield
```

Your projects keep their own files: the code, its history and `.softfield/` stay as they are. In
each project, run `git config --unset core.hooksPath` too, or its commits fail: the commit hook
calls `softfield`. This computer's settings stay in `~/.config/softfield/`, the database by
default in `~/.local/share/software-factory/`, and its copies in the folder you chose. Delete
them if you don't want them.

## How Softfield updates itself

`softfield update` brings the newest Softfield, with the versions of OpenCode, pi and Copilot it
was tested with. Claude Code updates itself, and LM Studio is yours to update.

What Softfield depends on is updated once a week, here, in this repo: at the week's first pick the
author's runner takes the latest OpenCode, pi, Copilot, Node, Python and Python packages, runs every
check on them, and commits them to `main` when they pass. When one fails, nothing changes and the
dashboard says which. To keep one of the three programs at a version, write it without `^` in
`runner/node/package.json`.

**The author's setup** is different, to work on Softfield and run it at once. `softfield` runs
from `~/.local/share/softfield/live`, a second checkout of this repo's `main`. When `main` moves
(a merged ticket, an approved plan, a terminal session's commit), the runner moves `live` to it at
its next pick and restarts on the new code; the dashboard reloads by itself. A merge that changes
`pyproject.toml` or `uv.lock` reinstalls first. Jobs never work in `live`, so a bad branch can't
break the running factory. With the runner off, `softfield update` does the same move by hand.

## Known gaps

- **Barely tried on another computer.** The steps were tried once in an empty home folder on the
  author's, with a stand-in for Claude, so no real job ran. A first install on another computer,
  a Mac, was started on 24 December 2026, and no job is known to have run there yet. Some step
  may be missing from this page.
- **Most of `docs/` is not in the installed package,** only the workflow. Read the other pages,
  such as the phone's steps, on GitHub. A job on an installed copy can't open them.
- **Pictures for reviews** need Playwright and its browser, which the install doesn't include.
  A project with pages gets its reviews without them.

## Working on Softfield

Start with [`AGENTS.md`](AGENTS.md): the code and test rules, for anyone, with any agent or none.
You don't need to run the factory to work here, but do the first two [Start](#start) commands
once: the checks read the settings `softfield setup` writes, and the commit hook calls the installed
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
