# Milestone F332: A one-page "What Softfield is", and a README that opens with it

> **State:** idea · **Area:** factory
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
