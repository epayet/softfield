# What Softfield is

Softfield aims to let one person run a software factory: you decide what gets built and how the factory works; agents do the building; a program with no AI in it decides what reaches main.

**In one line:** Softfield is the management layer for coding agents: mechanical gates, routing measured on your own work, and an owner who governs, with the agents you choose underneath.

## How the work flows
You plant an idea on the dashboard, from a phone if you like. A lead (which model leads is a setting: today a Claude model, Opus by default) plans it with you: questions, a mock-up when a page changes, decisions, tickets. Nothing is queued until you approve, unless you planted the idea to be built without asking. A runner takes the tickets in the board's order: a local model on your own GPU tries first, a stronger cloud model takes the attempts it fails, and the lead takes what's left. Each branch is merged only when a program says it passes. When a card is done, it is reviewed and waits for your sign-off.

## Highlights
1. **Run it from your phone.** Leave the factory on and go. A notification tells you when something needs you, once you have [set notifications up](notifications-on-the-phone.md). At home, the dashboard opens on your phone: plan, approve, reorder the work and sign it off while the line runs.
2. **A program accepts the work, not a model.** Before a developer's branch reaches main, the runner checks it with no AI involved: no protected file touched, no test skipped, no new dependency, the project's own checks and its whole suite green, and the new tests failing on main's code, so they really test the change (a refactor or a tests-only ticket is the exception). The lead's own tickets may touch protected files, and still need the project's checks and whole suite green. An agent can't talk its way past a gate.
3. **You choose the agents, from your own numbers.** You set which model leads (a Claude model today), writes the code, takes the last attempt or checks the work. Every attempt's result and cost is recorded on your machine. In Softfield's own factory, a change of routing is a written decision built on those numbers ([ADR 58](../.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md) moved the last attempt to Sonnet after 213 tickets).
4. **It improves itself and your projects, and learns your taste.** Every review has a Factory section; a lesson becomes a check the runner runs, or a line in the agents' instructions; the learnings log in [ADR 02](../.softfield/adr/02-software-factory.md) keeps the history. Your preferences are plain text files: how to work with you, read by every Claude job, and your engineering taste, read by the developers too. The lead suggests new lines; you keep, change or drop each one.
5. **The owner holds the authority.** How the factory works changes only through decisions the owner accepts (ADRs). A change to a page comes with a mock-up, today beside proposed. The owner approves each plan, orders all the work on one board and signs off each card.
6. **Personal scale, local first.** One owner, and one subscription put to good use: it can run on Claude alone, and a model on your own GPU saves its allowance. Every project's state (tickets, cards, decisions, reviews) is plain files in its `.softfield/`, in git. A new project starts on your computer and is pushed nowhere until you give it a remote.
7. **It builds itself.** Softfield is built by its own factory, and merging into main releases it.

## What it is not
Not an agent: it runs Claude Code, OpenCode with local models, and GitHub Copilot. Not a team product: one owner, one machine. Not hosted: it runs on your machine, and your code goes only where your agents' models and your own git remote take it.

## Compared with, as of December 2026
These change monthly; the links are where to check.
- **[Devin](https://devin.ai)** (Cognition): a closed cloud agent for teams, with its own models; a task goes in, a pull request comes out.
- **[Factory](https://factory.com/news/missions)**: Missions split an orchestrator, workers and validators, each on its own model, after you approve the plan; its validators are models that run the tests and judge; its router picks models by Factory's judgement.
- **[OpenHands Agent Canvas](https://www.openhands.dev/product/canvas)**: an open-source, self-hosted console that runs Claude Code, Codex, Gemini, OpenCode and its own agent side by side. No planning or governance layer.
- **[GitHub Agent HQ](https://github.blog/news-insights/company-news/welcome-home-agents/)**: one place to run Claude, Codex and Copilot on GitHub, with policies for an enterprise's admins.

What they share with Softfield: several agents at once, cheaper models with escalation, isolated branches. The industry is converging on this shape; what stays different is above.

More: [how it works](how-it-works.md), [the workflow](workflow.md), [why a factory](../.softfield/adr/02-software-factory.md).
