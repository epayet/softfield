# Milestone F332: A one-page "What Softfield is", and a README that opens with it

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-24. Base: git tag `f332-write-a-one-page-what-softfield-start`. Report: [`.softfield/reviews/f332-write-a-one-page-what-softfield.md`](../reviews/f332-write-a-one-page-what-softfield.md).
> Planted by the owner on 2026-12-01.

## Notes
Write a one-page "What Softfield is" (docs/what-softfield-is.md) and use it to rewrite the top of README.md, so a newcomer understands in a minute what Softfield is and how it differs from other agent tools. Lead with what it wants to be, not today's rough edges. The research below was done on 2026-12-01 (sources at the end): use it as a starting point, not as truth. It came mostly from review sites that disagree with each other, and these products change monthly, so search again wherever it matters (anything you quote, anything that has likely moved, anything that would change what sets us apart) and correct it.

Research, 2026-12-01 (mostly review sites, which disagree on prices and versions):
- Devin (Cognition): four products (Cloud agent, CLI, Desktop which was Windsurf, Devin Review). Plans Free/Pro $20/Max $200/Teams since Apr 2026, extra usage at API rates. Own model SWE-2.1 (24 Nov). Closed, cloud, for teams: a task goes in, a pull request comes out.
- OpenHands: Agent Canvas is a free, MIT-licensed, self-hosted console that runs Claude Code, Codex, Gemini CLI, OpenCode and its own agent side by side, each in its own git worktree, through the open Agent Client Protocol (ACP). Its own agent runs local models. Also a cloud version, Enterprise (May 2026) and an SDK. No planning or governance layer.
- Factory (Droids): Missions set three models separately: orchestrator, worker, validation worker (our lead, developer, checkpoint). Factory Router moves a session to a stronger model when one struggles (private preview). Automations, an auto-maintained repo wiki, an agent-readiness score per repo. Droid 1.0 on 29 Oct. Pro to Max $20–200, Teams, Enterprise with on-prem and air-gapped options.

No longer unique to us: managing several agents, routing to cheaper models with escalation, isolated parallel worktrees. The industry is converging on our shape.

What still sets us apart (the page's spine):
1. A program with no AI in it accepts the work (allowed files, protected paths, existing tests unchanged, check-all); Factory's validator is a model.
2. Routing learned from your own results on your own machine, kept in the open (known range, ADR 58), not a vendor's closed router.
3. The process improves itself: lessons become checks, every review has a Factory section, ADR 02's learnings log.
4. The owner holds the authority: ADRs, plan approval, sign-off, the board's order, steering from a phone.
5. Personal scale and local first: one owner, a subscription plus a GPU, all state in .softfield/.
6. It builds itself and releases on merge.
One line: others sell capable workers and increasingly a supervisor; Softfield is the management layer (mechanical gates, measured routing, an owner who governs), with any agent underneath.

Sources: activepieces.com/blog/devin-ai-pricing-2026-plans-and-real-cost-per-task, openhands.dev/product/canvas, github.com/OpenHands/OpenHands/issues/14374, docs.factory.com/model-independence/factory-router, factory.ai/news/factory-router, docs.factory.ai/enterprise/models-llm-gateways-and-integrations

## Plan (lead, 2026-12-01)
- One lead ticket, `f332-01-what-softfield-is`: writes `docs/what-softfield-is.md` from the draft below (as the owner leaves it), replaces the opening of `README.md` with a short version of it, and adds a test that keeps the page's links true.
- It waits for `f255-01-a-welcoming-readme` (F255, A README that welcomes people who want to use or work on Softfield), which rewrites the whole README and is already queued. F332 then replaces only F255's opening paragraph; F255's honest status line stays, lower down.
- No mock-up: neither file is a page the dashboard serves.

## The research, checked again (2026-12-01)
What changed from the owner's notes:
- **Factory's validators run the checks too.** Scrutiny validators run the test suite, lint and type checks alongside code-review agents ([factory.com/news/missions](https://factory.com/news/missions), [missions-architecture](https://factory.com/news/missions-architecture)). The difference is who decides: there "an independent validator decides", a model; here a program says yes or no, with rules no model can argue with (protected paths, no skipped test, no new dependency, new tests must fail on main).
- **Factory Router is generally available**, not in preview ([docs.factory.com](https://docs.factory.com/model-independence/factory-router)). It routes by Factory's own judgement; nothing says it learns from a customer's results, and the escalation signal isn't published.
- **Factory Missions also ask the owner to approve the plan** ([factory.com/news/missions](https://factory.com/news/missions)). So plan approval alone doesn't set us apart. The difference is that here the owner also decides how the factory works (ADRs), the order of all the work, and sign-off.
- **Routing here is measured, not learned.** No model or program tunes it by itself: the runner records every attempt's result and cost, the lead proposes a change from those numbers, the owner accepts it as an ADR, and it becomes one setting (ADR 58: the 213 tickets behind Sonnet's attempt 3). The page says "measured and decided in the open", not "learned".
- **GitHub's Agent HQ** (Oct 2025, Feb 2026) runs Claude, Codex and Copilot from one "mission control", with branch limits and admin policies ([github.blog](https://github.blog/news-insights/company-news/welcome-home-agents/)). It is governance for an enterprise's admins, not one owner's management layer, but it belongs in the comparison.
- **Devin's prices hold** (Free, Pro $20, Max $200, Teams; ACUs dropped on 14 April 2026), from third-party blogs only ([opencomputer.dev](https://opencomputer.dev/blog/devin-pricing/), [automationatlas.io](https://automationatlas.io/answers/devin-pricing-explained-2026/)). SWE-2.1 comes from a single blog: not quoted.
- **OpenHands Agent Canvas** runs Claude Code, Codex, Gemini, OpenCode and any ACP agent, on the OpenHands Agent Server ([github.com/OpenHands/OpenHands](https://github.com/OpenHands/openhands), [blog](https://www.openhands.dev/blog/introducing-agent-canvas)). One worktree per agent is reported by reviews, not by the official pages: the page doesn't quote it.

## Decisions
- **D1: the page compares shapes, never prices or versions.** Prices and model names move monthly and the sources disagree. The page says what each kind of tool does, names products only in one dated section at the bottom ("Compared with, as of December 2026") with links, and quotes nothing that the next month could make wrong.
- **D2: the README names no competitor.** Its top is durable: what Softfield is (two lines), the one line, the four things that set it apart, a link to the page. Competitors live only in the page's dated section.
- **D3: claims are what the code does today; the ambition is said as an ambition.** "Lead with what it wants to be": the page opens with the aim (one person runs a software factory) and says "is" only for what the code does. Where the aim runs ahead (Softfield on other machines, F204), it says "aims to".
- **D4: a test keeps the page true:** every relative link in `docs/what-softfield-is.md` points at a file in the repo, and `README.md` links the page.
- **D5: the outdated attempt 3 in `docs/how-it-works.md` is fixed in the same ticket,** since the page links it: step 6 still says the lead writes a direction before attempt 3, which ADR 58 replaced with Sonnet doing the work.

## Draft of the page
The ticket starts from this text, as the owner leaves it.

> # What Softfield is
>
> Softfield aims to let one person run a software factory: you decide what gets built and how the factory works; agents do the building; a program with no AI in it decides what reaches main.
>
> **In one line:** other tools sell capable coding agents, and increasingly a supervisor for them. Softfield is the management layer: mechanical gates, routing measured on your own work, and an owner who governs, with any agent underneath.
>
> ## How the work flows
> You plant an idea on the dashboard, from a phone if you like. A lead (Claude Opus) plans it with you: questions, a mock-up when a page changes, decisions, tickets. Nothing is queued until you approve. A runner takes the tickets in the board's order: a local model on your own GPU tries first, a stronger cloud model takes the attempts it fails, and the lead takes what's left. Each branch is merged only when a program says it passes. When a card is done, it is reviewed and waits for your sign-off.
>
> ## What sets it apart
> 1. **A program accepts the work, not a model.** Before a branch reaches main, the runner checks it with no AI involved: no protected file touched, no test skipped, no new dependency, the project's own checks and its whole suite green, and the new tests failing on main's code, so they really test the change. An agent can't talk its way past a gate. Other tools validate with a model that runs the tests and then judges.
> 2. **Routing measured on your own work, and decided in the open.** Every attempt's result and cost is recorded on your machine. Which model takes which attempt is one setting, changed only by a written decision built on those numbers (ADR 58 moved the last attempt to Sonnet after 213 tickets). No vendor's closed router chooses for you.
> 3. **The process improves itself.** Every review has a Factory section; a lesson becomes a check the runner runs, or a line in the agents' instructions; the learnings log in ADR 02 keeps the history.
> 4. **The owner holds the authority.** How the factory works changes only through decisions the owner accepts (ADRs). The owner approves each plan, orders all the work on one board, signs off each card, and steers from a phone, while the line runs.
> 5. **Personal scale, local first.** One owner, a Claude subscription and a GPU. Every project's state (tickets, cards, decisions, reviews) is plain files in its `.softfield/`, in git.
> 6. **It builds itself.** Softfield is built by its own factory, and merging into main releases it.
>
> ## What it is not
> Not an agent: it runs Claude Code, OpenCode with local models, and GitHub Copilot. Not a team product: one owner, one machine. Not hosted: it runs on your machine, and your code goes only where your agents' models and your own git remote take it.
>
> ## Compared with, as of December 2026
> These change monthly; the links are where to check.
> - **Devin** (Cognition): a closed cloud agent for teams, with its own models; a task goes in, a pull request comes out.
> - **Factory**: Missions split an orchestrator, workers and validators, each on its own model, after you approve the plan; its validators are models that run the tests and judge; its router picks models by Factory's judgement.
> - **OpenHands Agent Canvas**: an open-source, self-hosted console that runs Claude Code, Codex, Gemini, OpenCode and its own agent side by side. No planning or governance layer.
> - **GitHub Agent HQ**: one place to run Claude, Codex and Copilot on GitHub, with policies for an enterprise's admins.
>
> What they share with Softfield: several agents at once, cheaper models with escalation, isolated branches. The industry is converging on this shape; what stays different is above.
>
> More: [how it works](how-it-works.md), [the workflow](workflow.md), [why a factory](../.softfield/adr/02-software-factory.md).
