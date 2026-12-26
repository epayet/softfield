# Milestone F335: README: start commands first, what makes Softfield different, and pictures

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-12-01.

## Notes
Improve what the what makes softfield unique section, and maybe readme with showcases. imo: - local first, configurable agent, can do a lot with just 1 subscription, factory improves itself and your projects, control, configurable taste that evolves with you, control from phone, make new projects that stay on your machine, mockups, adrs

## Plan (lead, 2026-12-26)
The owner, 2026-12-26: "Plan this card." and "Also move the important commands for someone new high in page".

**Expected outcome.** Someone who opens the README sees what Softfield is, the commands to start with, what makes it different in the owner's own points, and pictures of it at work, before any detail.

**Done when**
- the commands from install to a running factory come right after the opening lines, with what they need and the safety warning beside them
- "What makes it different" covers every point of the owner's note, each true of today's code
- the README shows three pictures of the dashboard, with no other project in them
- `docs/what-softfield-is.md` makes the same points at more length

### Decisions
- **D1: the README's new order:** what it is (one sentence) → Start → What makes it different → What it looks like → Status → How it works → the rest as today. It changes F332's opening (D2 there): the "In one line" paragraph leaves the README and stays in `docs/what-softfield-is.md`; four points become seven.
- **D2: the start commands are written once.** They move from "Install" to "Start". "Install" keeps the explanations and its table of questions, "Your first project" keeps `doctor` and `create`.
- **D3: the warning moves up with the commands:** agents run with your rights, and the dashboard has no password. Raised alone, the commands would be read before it.
- **D4: a claim is what the code does today** (F332 D3). So: the lead is always Claude; "local first" doesn't say your code never leaves the computer; "improves itself" says the owner accepts each change.
- **D5: pictures show Softfield's own project only,** which its public repo already publishes. They come from a copy of the database without the other projects, taken by a small script kept beside them, because the pages change often.
- **D6: no other project is named** unless the owner picks some.
- **D7: nothing tests the README** (F424 D4). The links in `docs/` stay tested by `tests/runner/test_cli.py`.
- **Builds on:** the README and `docs/what-softfield-is.md`; `copy` in `runner/backup.py` and the `[shots]` way of serving a copy. **Makes removable:** the README's "In one line" paragraph and the command block of "Install", both removed in 01.
- No mock-up: the README is no page the dashboard serves. The words are below instead.

### Tickets
| Ticket | What | Who | Difficulty | Waits for |
|---|---|---|---|---|
| f335-01-readme-start-and-difference | D1 to D4 | lead | 3 | none |
| f335-02-pictures-in-the-readme | D5 | lead | 5 | 01 |

## Draft of the README's top
The ticket starts from this text, as the owner leaves it.

> # Softfield
>
> Softfield aims to let one person run a software factory on their own computer: you decide what gets built, agents build it, and a program with no AI in it decides what reaches main.
>
> ## Start
>
> ```sh
> uv tool install git+https://github.com/epayet/softfield
> softfield setup        # a few questions, then this computer's settings
>
> cd my-project          # a repo you have, or an empty folder
> softfield init         # Claude opens and sets the project up with you
> softfield create       # adds it to the factory, if Claude hasn't already
>
> softfield run          # the factory works; leave it open
> softfield dashboard    # in another terminal: plan, approve and follow
> ```
>
> You need [git, uv and a Claude subscription with Claude Code](#what-you-need). On Windows, do it all inside WSL2.
>
> **Know this first:** the agents run commands on your computer with your rights, and the dashboard has no password.
>
> Afterwards, `softfield` alone says where things are, and `softfield --help` lists every command. Each step is explained in [Install](#install) and [Your first project](#your-first-project).
>
> ## What makes it different
>
> - **You stay in control.** You approve every plan, order the work and sign off the result, from your phone on your home network if you like. A program runs the checks before each merge, and no model can talk its way past it.
> - **You see it before it is built.** A change to a page comes with a mock-up, today beside proposed. A big decision is written down as a short record (an ADR) and waits for your yes.
> - **It learns your taste.** Your preferences are plain text files that every job reads. As you work, the lead suggests new lines; you keep, change or drop each one.
> - **It improves itself, and your projects.** Each review looks for lessons, and they become checks and instructions for the next jobs. You accept the changes to how it works. Softfield is built by its own factory.
> - **Local first.** Your projects, plans and decisions are files in git on your computer. A new project starts there and stays there until you give it a remote. Only what the agents read goes to the models you chose.
> - **One subscription goes a long way.** A Claude subscription is enough. Add a model running on your own computer and it writes the code first, which saves your allowance for planning and reviews.
> - **You choose the agents.** Claude leads; you set which model writes the code, takes the last attempt or checks the work. Every attempt's result is recorded, so you choose from your own numbers.
>
> More in [What Softfield is](docs/what-softfield-is.md).
>
> ## What it looks like
>
> *(three pictures, ticket 02)*
>
> **Built with it:** Softfield itself. From late September to 26 December 2026, its factory finished more than 250 cards, and a model running on the author's own computer wrote about 400 of its merged tickets.

## What was found (2026-12-26)
- **Two places say what makes Softfield different:** four bullets at the top of `README.md`, and six points under "What sets it apart" in `docs/what-softfield-is.md` (F332, A one-page "What Softfield is"). Neither mentions mock-ups or the taste files. The README's top never mentions the phone, new projects or the subscription.
- **The commands start at line 57 of the README today,** below the status, how it works and what you need.
- **Each point against the code:** the taste files and the suggestions are the Memory page's; new projects start from the Projects page or `softfield init`; only a project with an `origin` is ever pushed (`remote_of`, `runner/push.py`); the phone needs `softfield dashboard --lan`; Claude alone is one of `softfield setup`'s choices.
- **The numbers** (metrics database, 26 December): 256 of Softfield's cards done; merged tickets by author: 400 the local model, 305 Opus, 280 Sonnet. All projects since 27 September: about $3,060 of Claude at API prices. The README leaves the dollars out: Copilot and Ollama's cloud models did some jobs too, so they don't prove "one subscription".
- **Pictures:** the review's own (`runner/shots.py`) are full pages from the real database, which names every project, so they can't be reused.
- **A push can come before this card's sign-off:** another card's sign-off sends main up to its own commit. So nothing private may reach main, not even for a day.
- **Two waiting tickets of F204, A friend can install Softfield and use it on any project,** edit the "Install" table and its count of questions (f204-16, f204-17). F335 leaves both alone.
- **Not checked:** which of the owner's other projects have a public repo.
