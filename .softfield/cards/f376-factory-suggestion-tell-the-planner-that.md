# Milestone F376: Tell the planner and lead tickets who has the web and who doesn't

> **State:** done · **Area:** factory · **Origin:** review · **From:** M2 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-10. Base: git tag `f376-factory-suggestion-tell-the-planner-that-start`. Report: [`.softfield/reviews/f376-factory-suggestion-tell-the-planner-that.md`](../reviews/f376-factory-suggestion-tell-the-planner-that.md).
> Planted by the owner on 2026-12-09.

## Notes
factory suggestion: Tell the planner that a headless lead ticket has no web search, so anything it must look up online goes into the ticket while planning. From M2's review. -- me: this was on purpose I think? is it clear to the planner and the lead what they can and cannot do tho?

## What happens today
- Only planner jobs have the web, on purpose: [ADR 33](../adr/33-the-planner-can-search-the-web.md) item 3 keeps it from developers, lead tickets, checkpoints, escalations and reviews ("they build from a ticket and gain nothing from the web but risk"). Developers are denied it in `runner/templates/opencode.json` too.
- The planner's brief says only what it *can* do: one line, `_WEB` in `runner/planner.py`, "You may search and read the web". Nothing says the tickets it writes run without it, so a plan can say "use the current API of X" and leave the looking-up to a job that can't.
- A lead ticket's brief (`LEAD_TICKET` in `runner/prompts.py`) doesn't name the web either way: a refused `WebSearch` is the first it hears of it, and it may then guess from memory instead of saying the fact is missing.

## Decisions
- **D1. The planner's web line says who else has it.** `_WEB` gains one sentence: nothing else the factory runs has the web, so a fact a ticket needs from a page (a version, an API's shape, a price) goes into its Context while planning, with its link. Builds on ADR 33 item 4's line; adds no mechanism.
- **D2. A lead ticket's brief says it has no web.** `LEAD_TICKET` gains one sentence: if the ticket needs a fact from the web that it doesn't give, change nothing and say which fact in the final message (the existing "can't be done as written" path), never guess it.
- **D3. No ADR.** Both lines state ADR 33 item 3 as accepted; no job gains or loses a tool.

## Done when
- the planner's prompt, on a card's thread and the general one, says once that the tickets it writes have no web and carry what they need from a page (f376-01)
- a lead ticket's prompt says it has no web and stops rather than guesses (f376-01)
- no job's tool list changes (f376-01)
