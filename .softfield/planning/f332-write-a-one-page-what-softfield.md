# F332: A one-page "What Softfield is", and a README that opens with it

The planning thread behind F332's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 17:47

> Write a one-page "What Softfield is" (docs/what-softfield-is.md) and use it to rewrite the top of README.md, so a newcomer understands in a minute what Softfield is and how it differs from other agent tools. Lead with what it wants to be, not today's rough edges. The research below was done on 2026-12-01 (sources at the end): use it as a starting point, not as truth. It came mostly from review sites that disagree with each other, and these products change monthly, so search again wherever it matters (anything you quote, anything that has likely moved, anything that would change what sets us apart) and correct it.
>
> Research, 2026-12-01 (mostly review sites, which disagree on prices and versions):
> - Devin (Cognition): four products (Cloud agent, CLI, Desktop which was Windsurf, Devin Review). Plans Free/Pro $20/Max $200/Teams since Apr 2026, extra usage at API rates. Own model SWE-2.1 (24 Nov). Closed, cloud, for teams: a task goes in, a pull request comes out.
> - OpenHands: Agent Canvas is a free, MIT-licensed, self-hosted console that runs Claude Code, Codex, Gemini CLI, OpenCode and its own agent side by side, each in its own git worktree, through the open Agent Client Protocol (ACP). Its own agent runs local models. Also a cloud version, Enterprise (May 2026) and an SDK. No planning or governance layer.
> - Factory (Droids): Missions set three models separately: orchestrator, worker, validation worker (our lead, developer, checkpoint). Factory Router moves a session to a stronger model when one struggles (private preview). Automations, an auto-maintained repo wiki, an agent-readiness score per repo. Droid 1.0 on 29 Oct. Pro to Max $20–200, Teams, Enterprise with on-prem and air-gapped options.
>
> No longer unique to us: managing several agents, routing to cheaper models with escalation, isolated parallel worktrees. The industry is converging on our shape.
>
> What still sets us apart (the page's spine):
> 1. A program with no AI in it accepts the work (allowed files, protected paths, existing tests unchanged, check-all); Factory's validator is a model.
> 2. Routing learned from your own results on your own machine, kept in the open (known range, ADR 58), not a vendor's closed router.
> 3. The process improves itself: lessons become checks, every review has a Factory section, ADR 02's learnings log.
> 4. The owner holds the authority: ADRs, plan approval, sign-off, the board's order, steering from a phone.
> 5. Personal scale and local first: one owner, a subscription plus a GPU, all state in .softfield/.
> 6. It builds itself and releases on merge.
> One line: others sell capable workers and increasingly a supervisor; Softfield is the management layer (mechanical gates, measured routing, an owner who governs), with any agent underneath.
>
> Sources: activepieces.com/blog/devin-ai-pricing-2026-plans-and-real-cost-per-task, openhands.dev/product/canvas, github.com/OpenHands/OpenHands/issues/14374, docs.factory.com/model-independence/factory-router, factory.ai/news/factory-router, docs.factory.ai/enterprise/models-llm-gateways-and-integrations

## The lead, 2026-12-01 18:00

> I checked your research against the vendors' own pages. Four facts change what sets us apart. The draft page is in the card doc, ready for you to edit, and there is one ticket. The ticket passed `softfield check-tickets`.
>
> 1. **Factory's validators run the tests too**: Your note said Factory's validator is a model. It is, but it isn't only a model. Its scrutiny validators run the test suite, lint and type checks, then review agents judge the result (factory.com/news/missions, factory.com/news/missions-architecture). So the difference isn't 'tests against a model'. It's who decides: there, a model decides; here, a program decides. Our program also holds rules no agent can argue with: no protected file touched, no test skipped, no new dependency, and new tests must fail on main's code. Point 1 of the page now says exactly that.
>    Action: Point 1 of the draft says it this way.
> 2. **Factory Router is out of preview, and our routing is measured, not learned**: Factory's own docs say the router is generally available (docs.factory.com/model-independence/factory-router). It picks models by Factory's own judgement, and it doesn't publish what makes it switch. Our routing isn't 'learned' either: nothing tunes itself. The runner records every attempt's result and cost. The lead proposes a change from those numbers, you accept it as an ADR, and it becomes one setting (ADR 58, built on 213 tickets). 'Measured on your own work, decided in the open' is true and still sets us apart. 'Learned' would overclaim.
>    Action: The draft's point 2 uses the honest wording.
> 3. **Factory also asks you to approve the plan**: In Factory, you approve a Mission's plan before it runs (factory.com/news/missions), so plan approval alone doesn't set us apart. What still does: how the factory itself works changes only through ADRs you accept, there's one board order for all the work, there's sign-off, and you steer from a phone while the line runs.
>    Action: Point 4 of the draft leads with ADRs, not with plan approval.
> 4. **GitHub Agent HQ belongs in the comparison**: Your research left it out. Agent HQ (October 2025, widened in February 2026) runs Claude, Codex and Copilot from one 'mission control', with branch limits and policies for an enterprise's admins (github.blog, 'Introducing Agent HQ'). That's governance for an organisation's admins, not one owner's management layer, but newcomers will ask about it.
>    Action: Add it as the fourth product in the page's comparison section.
> 5. **No prices or model versions on the page**: Devin's plans hold (Free, Pro $20, Max $200, Teams; per-use ACU billing dropped on 14 April 2026), but only third-party blogs say so (opencomputer.dev, automationatlas.io). SWE-2.1 rests on a single blog. OpenHands' one-worktree-per-agent comes from reviews, not from its own pages. Anything like that would be wrong within a month. I recommend the page compares how each tool works, in one dated 'Compared with, as of December 2026' section with links, and quotes no prices or versions (D1). The alternative is a dated price table, which someone would have to keep up to date.
>    Action: D1 in the card doc.
> 6. **The README names no competitor**: The README is read for years and a comparison goes stale in months. So its top gets two lines on what Softfield is, your one line, the four strongest points and a link to the page. Competitors are named only in the page's dated section (D2). The page leads with the aim and says 'is' only for what the code does today (D3).
>    Action: D2 and D3.
> 7. **It waits for F255, A README that welcomes people who want to use or work on Softfield**: F255's ready ticket f255-01 rewrites the whole README, opening paragraph included. That's the same lines, but a different aim (getting a newcomer installed), so it isn't a repeat. F332's ticket waits for it, then replaces only that opening paragraph. F255's honest status line stays lower down. Done in the other order, the two tickets would overwrite each other.
>    Action: The ticket depends on f255-01-a-welcoming-readme.
> 8. **One out-of-date step in how-it-works.md, which the page links to**: Step 6 of docs/how-it-works.md still says the lead writes a direction before a developer's third attempt. ADR 58 replaced that with Sonnet doing the work itself. A newcomer who follows the link would read the old version.
>    Action: The same ticket fixes that step (D5). A test checks every link on the page still points at a real file (D4).
> 9. **Edit the draft before you approve**: The full page is in the card doc under 'Draft of the page'. The ticket keeps your words and changes only a fact the code contradicts. If you'd rather drop a point than tone it down, now is the time. The page is about 60 lines; the README gets the short version.
>    Action: Comment here on any line of the draft and I'll revise it.
> 10. **No mock-up**: Neither file is a page the dashboard shows.
>    Action: Nothing.
>
> Proposals:
> - F332: a one-page "What Softfield is" and the README's opening (plan)
