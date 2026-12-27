# Milestone F335: README: start commands first, what makes Softfield different, and pictures

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-12-01.

## Notes
Improve what the what makes softfield unique section, and maybe readme with showcases. imo: - local first, configurable agent, can do a lot with just 1 subscription, factory improves itself and your projects, control, configurable taste that evolves with you, control from phone, make new projects that stay on your machine, mockups, adrs

## Plan (lead, 2026-12-26)
The owner, 2026-12-26: "Plan this card." and "Also move the important commands for someone new high in page".

**Expected outcome.** Someone who opens the README sees what Softfield is, the commands to start with, its highlights in the owner's own points, and pictures of it at work, on one short page. Everything else is one link away.

**Done when**
- the commands from install to a running factory come right after the opening lines, with what they need and the safety warning beside them
- "Highlights" covers every point of the owner's note, each true of today's code, and claims nothing about other tools
- the README shows three pictures of the dashboard, with no other project in them
- `docs/what-softfield-is.md` makes the same points at more length
- the README is about a third of its length of 27 December (324 lines), and `docs/guide.md` holds what left it
- `softfield doctor` gives a link to the phone's steps that works on an installed copy
- the Memory page shows the README's pictures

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

## Follow-up of 2026-12-27: shorter, "Highlights", and pictures on the Memory page
The owner, on the built card: remove "barely tried on another computer"; the Memory page doesn't show the pictures; Claude less mandatory in the words; the phone, leaving it on and notifications as a point; "Highlights" rather than "different"; what `docs/` is, and whether its absence from the package should be solved; a shorter README.

### Decisions
- **D8: the README is one short page,** about 110 lines: what it is → Start → Highlights → What it looks like → How it works → What you need → More → Licence. It replaces D1's order after "What it looks like". "Status" and "Known gaps" go. The draft below is the whole file.
- **D9: what leaves it goes to one page, `docs/guide.md`,** moved with its words: Install, Your first project, Every day, Make it yours, Always on, Where things live, Update and uninstall, How Softfield updates itself, Working on Softfield. One page, not several, and no CONTRIBUTING.md (F255 D1 stands). Its relative links are tested, as every page of `docs/` is.
- **D10: "Highlights", and no claim about other tools.** The same in `docs/what-softfield-is.md`, whose dated "Compared with" section stays: it states facts, with links.
- **D11: Claude in the words** (it softens D4): the highlights say Softfield makes good use of one subscription and can run on Claude alone. "What you need" still lists the subscription, because nothing works without it today: a newcomer without one would be stuck at `softfield init`.
- **D12: `docs/` stays out of the package,** but for `docs/workflow.md`, which jobs read. The one place that sends an installed user to a missing page, `softfield doctor`, gives its GitHub address instead.
- **D13: the Memory page draws the README's pictures that are files in the project** (it changes F424 D7, where every image was its words). Only for `README.md`, and only png, jpg, gif and webp files that the README itself names, inside the project's folder, reached through no link. A picture on another site, an svg or a missing file stays as its words: the page still fetches nothing from other sites (`AGENTS.md`, rule 3). Each is drawn whole within the reading box; a tap opens it full size.
- **Builds on:** `_IMAGE` and `_blocks` in `factory_dashboard/memory.py`, and `milestone_shot` in `factory_dashboard/card.py` as the example of serving a picture. **Makes removable:** the README's "Status", "Known gaps" and the nine sections D9 moves, all removed in 04.

### Tickets
| Ticket | What | Who | Difficulty | Waits for |
|---|---|---|---|---|
| f335-03-doctor-links-the-phone-steps | D12 | lead (`runner/` is protected) | 2 | none |
| f335-04-short-readme-and-guide | D8 to D11 | lead | 4 | 03 |
| f335-05-pictures-on-the-memory-page | D13 | lead (it serves files) | 4 | none |

Mock-up of D13: [`.softfield/cards/f335-mockup/memory-pictures.html`](f335-mockup/memory-pictures.html).

### What was found (2026-12-27)
- **`docs/` is for people:** what Softfield is, how it works, the workflow, the phone's steps. Beside it, `runner/instructions/` is what the factory tells its agents (shipped), and `.softfield/` is this project's own cards, decisions and tickets (not shipped). Jobs cite `docs/workflow.md` only, and the package has it (`pyproject.toml`, F204's f204-07).
- **`PHONE_STEPS`** (`runner/setup.py`) prints `docs/notifications-on-the-phone.md`, a path an installed copy doesn't have.
- **The Memory page** turns every image into its words in italics (`_no_images`, `factory_dashboard/memory.py`), as F424 decided so that nothing is fetched from other sites. A file of the project isn't concerned by that reason.
- **The lead is Claude's today:** `run_claude` (`runner/claude.py`) and the `softfield init` and `softfield lead` sessions are Claude Code's. The idea of another lead is proposed as its own card.
- **Notifications:** `softfield notify setup`, through ntfy, arrive anywhere; the page a tap opens is on the home network only (`docs/notifications-on-the-phone.md`).
- **`docs/how-it-works.md` is out of date:** its "Results so far" stops at the first milestone, and it says the lowest ticket number goes first, where the board's order decides (ADR 45). Proposed as its own card.
- **Not tried:** the mock-up wasn't opened in a browser.

## Before and after
The README is folded on the page, and a picture can't unfold it: every file's "Read it" says the same words. So this picture shows the page only; the README's own pictures are checked by hand and by the ticket's tests.
- `/memory`

## Draft of the README
The whole file (D8). Ticket 04 starts from this text, as the owner leaves it.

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
> Check [what you need](#what-you-need) first. Each step is explained in [the guide](docs/guide.md), and `softfield --help` lists every command.
>
> **Know this first:** the agents run commands on your computer with your rights. The dashboard has no password: anyone who can open it can approve plans, so open it to your network (`softfield dashboard --lan`) only where you trust everyone on it.
>
> ## Highlights
>
> - **Run it from your phone.** Leave the factory on and go. A notification tells you when something needs you. At home, open the dashboard on your phone to plan, approve, reorder the work and sign it off.
> - **You stay in control.** You approve every plan, unless you plant an idea to be built without asking. A program runs the checks before each merge, and no model can talk its way past it.
> - **You see it before it is built.** A change to a page comes with a mock-up, today beside proposed. A big decision is written down as a short record (an ADR) and waits for your yes.
> - **It learns your taste.** Your preferences are plain text files that the jobs read. As you work, the lead suggests new lines; you keep, change or drop each one.
> - **It improves itself, and your projects.** Each review looks for lessons, and they become checks and instructions for the next jobs. You accept the changes to how it works.
> - **Local first.** Your projects, plans and decisions are files in git on your computer. A new project stays there until you give it a remote. Only what the agents read goes to the models you chose.
> - **It makes good use of one subscription.** It can run on Claude alone. Add a model on your own computer and that one writes the code first, which saves your allowance for planning and reviews.
> - **You choose the agents.** You set which model leads, writes the code, takes the last attempt or checks the work, and every attempt's result is recorded, so you choose from your own numbers.
>
> More in [What Softfield is](docs/what-softfield-is.md).
>
> ## What it looks like
>
> *(the three pictures and their lines, as they are)*
>
> **Built with it:** Softfield itself. From late September to 26 December 2026, its factory finished more than 250 cards, and a model running on the author's own computer wrote about 400 of its merged tickets.
>
> ## How it works
>
> 1. **Plant** an idea on the dashboard, as a card.
> 2. The lead **plans** it with you; you approve the plan.
> 3. The plan becomes **tickets**, small and each with its own acceptance criteria.
> 4. **Developers** build them, one at a time, tests included.
> 5. The **runner** merges only what passes the checks. You **sign off** the finished result.
>
> ## What you need
>
> - **[git](https://git-scm.com)**, with your name and email set, and **[uv](https://docs.astral.sh/uv/)**, which fetches Python by itself.
> - **[Claude Code](https://code.claude.com/docs)**, logged in to a Claude subscription. Today the lead runs on it.
> - Optional: a **local model**, served by [LM Studio](https://lmstudio.ai) and run by [OpenCode](https://opencode.ai), to write the code first. Without one, Claude writes it all, and at a usage limit the factory waits for the reset.
> - Optional: **[Docker](https://docs.docker.com)** with Compose, to run your projects from the dashboard.
>
> On Windows, do it all inside WSL2. Your project can be in **any language** whose linter and tests run from the command line.
>
> ## More
>
> - [The guide](docs/guide.md): setup's questions, your first project, every day, settings, always on, updating and uninstalling.
> - [Notifications on your phone](docs/notifications-on-the-phone.md).
> - [What Softfield is](docs/what-softfield-is.md), [how it works](docs/how-it-works.md) in detail, and [why it is built this way](.softfield/adr/30-many-projects-one-factory.md).
> - To work on Softfield itself, start with [`AGENTS.md`](AGENTS.md), then [the guide's last part](docs/guide.md#working-on-softfield).
>
> ## Licence
>
> MIT: see [LICENSE](LICENSE).

## What was found (2026-12-26)
- **Two places say what makes Softfield different:** four bullets at the top of `README.md`, and six points under "What sets it apart" in `docs/what-softfield-is.md` (F332, A one-page "What Softfield is"). Neither mentions mock-ups or the taste files. The README's top never mentions the phone, new projects or the subscription.
- **The commands start at line 57 of the README today,** below the status, how it works and what you need.
- **Each point against the code:** the taste files and the suggestions are the Memory page's; new projects start from the Projects page or `softfield init`; only a project with an `origin` is ever pushed (`remote_of`, `runner/push.py`); the phone needs `softfield dashboard --lan`; Claude alone is one of `softfield setup`'s choices.
- **The numbers** (metrics database, 26 December): 256 of Softfield's cards done; merged tickets by author: 400 the local model, 305 Opus, 280 Sonnet. All projects since 27 September: about $3,060 of Claude at API prices. The README leaves the dollars out: Copilot and Ollama's cloud models did some jobs too, so they don't prove "one subscription".
- **Pictures:** the review's own (`runner/shots.py`) are full pages from the real database, which names every project, so they can't be reused.
- **A push can come before this card's sign-off:** another card's sign-off sends main up to its own commit. So nothing private may reach main, not even for a day.
- **Two waiting tickets of F204, A friend can install Softfield and use it on any project,** edit the "Install" table and its count of questions (f204-16, f204-17). F335 leaves both alone.
- **Not checked:** which of the owner's other projects have a public repo.
