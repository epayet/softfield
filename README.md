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

Check [what you need](#what-you-need) first. Each step is explained in [the guide](docs/guide.md),
and `softfield --help` lists every command.

**Know this first:** the agents run commands on your computer with your rights. The dashboard has
no password: anyone who can open it can approve plans, so open it to your network
(`softfield dashboard --lan`) only where you trust everyone on it.

## Highlights

- **Run it from your phone.** Leave the factory on and go. A notification tells you when something
  needs you. At home, open the dashboard on your phone to plan, approve, reorder the work and sign
  it off.
- **You stay in control.** You approve every plan, unless you plant an idea to be built without
  asking. A program runs the checks before each merge, and no model can talk its way past it.
- **You see it before it is built.** A change to a page comes with a mock-up, today beside
  proposed. A big decision is written down as a short record (an ADR) and waits for your yes.
- **It learns your taste.** Your preferences are plain text files that the jobs read. As you work,
  the lead suggests new lines; you keep, change or drop each one.
- **It improves itself, and your projects.** Each review looks for lessons, and they become checks
  and instructions for the next jobs. You accept the changes to how it works.
- **Local first.** Your projects, plans and decisions are files in git on your computer. A new
  project stays there until you give it a remote. Only what the agents read goes to the models you
  chose.
- **It makes good use of one subscription.** It can run on Claude alone. Add a model on your own
  computer and that one writes the code first, which saves your allowance for planning and reviews.
- **You choose the agents.** You set which model leads, writes the code, takes the last attempt or
  checks the work, and every attempt's result is recorded, so you choose from your own numbers.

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

## How it works

1. **Plant** an idea on the dashboard, as a card.
2. The lead **plans** it with you; you approve the plan.
3. The plan becomes **tickets**, small and each with its own acceptance criteria.
4. **Developers** build them, one at a time, tests included.
5. The **runner** merges only what passes the checks. You **sign off** the finished result.

## What you need

- **[git](https://git-scm.com)**, with your name and email set, and
  **[uv](https://docs.astral.sh/uv/)**, which fetches Python by itself.
- **[Claude Code](https://code.claude.com/docs)**, logged in to a Claude subscription. Today the
  lead runs on it.
- Optional: a **local model**, served by [LM Studio](https://lmstudio.ai), to write the code first.
  The program it works in, [OpenCode](https://opencode.ai) or [pi](https://pi.dev), comes with
  Softfield. Without one, Claude writes it all, and at a usage limit the factory waits for the
  reset.
- Optional: **[Docker](https://docs.docker.com)** with Compose, to run your projects from the
  dashboard.

On Windows, do it all inside WSL2. Your project can be in **any language** whose linter and tests
run from the command line.

## More

- [The guide](docs/guide.md): setup's questions, your first project, every day, settings, always
  on, updating and uninstalling.
- [Notifications on your phone](docs/notifications-on-the-phone.md).
- [What Softfield is](docs/what-softfield-is.md), [how it works](docs/how-it-works.md) in detail,
  and [why it is built this way](.softfield/adr/30-many-projects-one-factory.md).
- To work on Softfield itself, start with [`AGENTS.md`](AGENTS.md), then
  [the guide's last part](docs/guide.md#working-on-softfield).

## Licence

MIT: see [LICENSE](LICENSE).
