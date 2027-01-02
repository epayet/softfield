# How Softfield works

For someone who has just read the [README](../README.md). The exact rules are in [the workflow](workflow.md).

## From an idea to main

```mermaid
flowchart TD
  idea(["You plant an idea"]) --> plan["The lead plans it with you"]
  plan --> approve(["You approve the plan"])
  approve --> build["An agent builds one ticket, on its own branch"]
  build --> checks{"The runner's checks"}
  checks -->|pass| main["Merged into main"]
  checks -->|fail| retry["Another try, then a stronger agent"]
  retry --> checks
  main -->|"the card's last ticket"| review["The lead reviews the whole card"]
  review -->|"fixes needed"| build
  review -->|"ready"| signoff(["You sign off"])
```

An idea is a card on the board, and it moves through five columns:

1. **Seed:** you write the idea down, in a line or a page.
2. **Sprouting:** the lead, an AI model, reads your code and answers with questions, a plan and, when a page changes, a mock-up. You go back and forth until you approve.
3. **Planted:** the plan is cut into tickets. Each is a short text file: a goal, what to read, and what must be true at the end. Agents build them one at a time, tests included.
4. **Ripe:** every ticket is merged, and the lead has reviewed the whole card and had its findings fixed. You try the result.
5. **Harvested:** you signed it off.

The **runner** moves all this along. It is a plain program with no AI in it: it picks the next job, starts the agent, runs the checks and merges. The checks cover the project's own linter and tests, and also that nobody touched a protected file, skipped a test or added a dependency unasked. [The full list](workflow.md#per-task-loop) is in the workflow.

## What runs next

The board's order decides: you drag the cards, and the first ticket that can start is the next one. A ticket that waits for another is passed over until that one is merged. A card in the **fast lane** goes before the rest. With several projects, the order of the Projects page decides between them.

Claude's allowance matters too. When it runs low, the lead's tickets let the others go first. When it runs out, Claude's work waits for the reset, and a local model, if you have one, carries on.

## When something fails

- **A check fails:** the same developer tries again on its branch, with the check's output in hand.
- **It fails twice:** a stronger agent, if you set one, takes the last try.
- **It still fails:** the lead steps in. It finishes the work, rewrites the ticket or does it itself.
- **Nothing works:** the ticket is set apart and appears on your desk, with what went wrong and what the lead suggests. The other tickets go on.

Nothing reaches main in the meantime: failed work stays on its branch.

## What it asks of you

- **Approve** each plan, unless you planted the idea to be built without asking.
- **Decide** the big questions. The lead writes each one down as a short record, an ADR, and waits for your yes.
- **Sign off** each finished card, after trying it.

All three wait under "Needs you" on the dashboard. You can also pause everything, change the order, or write to the lead on any card.

## Where it is kept

A project's cards, tickets, decisions and reviews are text files in its `.softfield/` folder, in git with your code. The history of every job, and your conversations with the lead, are in a database on your computer.

## More

- [The workflow](workflow.md): every rule, check and limit.
- [What Softfield is](what-softfield-is.md): what sets it apart, and what it is not.
- [How a ticket is written](../runner/instructions/task-format.md).
