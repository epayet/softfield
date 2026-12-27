# Milestone F462: How it works: a short, current page for someone who has just read the README

> **State:** ready · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
1. What is wrong: Its results stop at the first milestone, and it says the lowest ticket number goes first, while the board's order decides.
2. What it should be: A plain overview for someone who has just read the README, with the details left to the workflow page.

## Plan (lead, 2026-12-27)
**Expected outcome.** Someone who has just read the README learns, in about two minutes, what happens to an idea, what runs next, what happens when something fails, and what the factory asks of them. The rules stay in the workflow page.

**Done when**
- `docs/how-it-works.md` is the draft below: about 50 lines instead of 78, with a smaller diagram
- it says the board's order decides what runs next, and has no results section
- nothing on it contradicts `docs/workflow.md`, whose first step names the board's order too

### Decisions
- **D1: the whole page is rewritten from the draft below,** not patched: it was written for the first project's early milestones, and mixes an overview with the runner's inner steps.
- **D2: no results on this page.** They go stale; the README's "Built with it" line has the numbers (F335).
- **D3: a detail that is a setting or a rule stays in `docs/workflow.md`** (the gates, the counts, allowance, commit authors). The draft uses the board's own column names, since the README's picture shows them.
- **D4: `docs/workflow.md` changes in one line:** step 1 of "Per-task loop" says the board's order decides (ADR 45). No rule changes.
- **Builds on:** `docs/workflow.md`, `docs/what-softfield-is.md`, and `test_the_docs_link_real_files` in `tests/runner/test_cli.py`, which checks the links. **Makes removable:** the page's "The queue", "What goes in a ticket" and "Results so far", all removed in 01.
- No test reads the words, as for the README (F424 D4). No mock-up: no page of the dashboard shows this file.

### Tickets
| Ticket | What | Who | Difficulty | Waits for |
|---|---|---|---|---|
| f462-01-how-it-works-rewritten | D1 to D4 | developer | 2 | none |

## Draft of the page
The whole file. The ticket copies it, as the owner leaves it.

> # How Softfield works
>
> For someone who has just read the [README](../README.md). The exact rules are in [the workflow](workflow.md).
>
> ## From an idea to main
>
> ```mermaid
> flowchart TD
>   idea(["You plant an idea"]) --> plan["The lead plans it with you"]
>   plan --> approve(["You approve the plan"])
>   approve --> build["An agent builds one ticket, on its own branch"]
>   build --> checks{"The runner's checks"}
>   checks -->|pass| main["Merged into main"]
>   checks -->|fail| retry["Another try, then a stronger agent"]
>   retry --> checks
>   main -->|"the card's last ticket"| review["The lead reviews the whole card"]
>   review -->|"fixes needed"| build
>   review -->|"ready"| signoff(["You sign off"])
> ```
>
> An idea is a card on the board, and it moves through five columns:
>
> 1. **Seed:** you write the idea down, in a line or a page.
> 2. **Sprouting:** the lead, an AI model, reads your code and answers with questions, a plan and, when a page changes, a mock-up. You go back and forth until you approve.
> 3. **Planted:** the plan is cut into tickets. Each is a short text file: a goal, what to read, and what must be true at the end. Agents build them one at a time, tests included.
> 4. **Ripe:** every ticket is merged, and the lead has reviewed the whole card and had its findings fixed. You try the result.
> 5. **Harvested:** you signed it off.
>
> The **runner** moves all this along. It is a plain program with no AI in it: it picks the next job, starts the agent, runs the checks and merges. The checks cover the project's own linter and tests, and also that nobody touched a protected file, skipped a test or added a dependency unasked. [The full list](workflow.md#per-task-loop) is in the workflow.
>
> ## What runs next
>
> The board's order decides: you drag the cards, and the first ticket that can start is the next one. A ticket that waits for another is passed over until that one is merged. A card in the **fast lane** goes before the rest. With several projects, the order of the Projects page decides between them.
>
> Claude's allowance matters too. When it runs low, the lead's tickets let the others go first. When it runs out, Claude's work waits for the reset, and a local model, if you have one, carries on.
>
> ## When something fails
>
> - **A check fails:** the same developer tries again on its branch, with the check's output in hand.
> - **It fails twice:** a stronger agent, if you set one, takes the last try.
> - **It still fails:** the lead steps in. It finishes the work, rewrites the ticket or does it itself.
> - **Nothing works:** the ticket is set apart and appears on your desk, with what went wrong and what the lead suggests. The other tickets go on.
>
> Nothing reaches main in the meantime: failed work stays on its branch.
>
> ## What it asks of you
>
> - **Approve** each plan, unless you planted the idea to be built without asking.
> - **Decide** the big questions. The lead writes each one down as a short record, an ADR, and waits for your yes.
> - **Sign off** each finished card, after trying it.
>
> All three wait under "Needs you" on the dashboard. You can also pause everything, change the order, or write to the lead on any card.
>
> ## Where it is kept
>
> A project's cards, tickets, decisions and reviews are text files in its `.softfield/` folder, in git with your code. The history of every job, and your conversations with the lead, are in a database on your computer.
>
> ## More
>
> - [The workflow](workflow.md): every rule, check and limit.
> - [What Softfield is](what-softfield-is.md): what sets it apart, and what it is not.
> - [How a ticket is written](../runner/instructions/task-format.md).

## What was found (2026-12-27)
- **Out of date in `docs/how-it-works.md`:** "Pick the lowest id" (step 1; ADR 45 made the board's order the only one); "Results so far" (three tickets of M1); "`softfield milestone N` starts a milestone" (the standing command is `softfield run`); "once F8 lands" (F8, done); the reserve switches as a question for the owner. The flowchart puts lead tickets before developer tickets, where the board mixes them.
- **Already fixed there:** the list of gates (F421) and the third attempt (F332).
- **`docs/workflow.md` step 1** says only "Pick the next", with no order.
- **The order across projects** is `project_round`'s in `runner/loop.py`: Run this now, a new project's setup, the fast lane, replies and queued jobs, then tickets by project. The draft keeps the part a newcomer needs.
- **The columns' names** are `STAGES` in `factory_dashboard/board.py`.
- **Who links the page:** `README.md` (twice), `AGENTS.md`, `docs/workflow.md`, `docs/what-softfield-is.md`; none links a heading inside it. F335's waiting short README links it as "in detail" and doesn't edit it.
- **Neither page is protected** (`.softfield/protected-paths.txt`). A developer did the last edit of this page (f421-01), as a `refactor: true` ticket, since the link test passes before and after.
