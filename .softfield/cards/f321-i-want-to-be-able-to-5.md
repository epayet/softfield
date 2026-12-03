# Milestone F321: Plant and build: the lead plans it and approves it on its own

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-03. Base: git tag `f321-i-want-to-be-able-to-5-start`. Report: [`.softfield/reviews/f321-i-want-to-be-able-to-5.md`](../reviews/f321-i-want-to-be-able-to-5.md).
> Planted by the owner on 2026-11-30.

## Notes
I want to be able to plant and accept plan without asking the lead. Full trust. I plant and it turns into tickets without me accepting, I can still look at that conversation though. From planning myself or suggestions from reviews. Currently I can plant or plant and ask the lead I want another one. Maybe plant and grow or plant without asking the lead not sure about the name

## Expected outcome
A third button, "Plant and build", on the Plant box and on every review's idea. The lead plans the idea as for "Plant and ask the lead", and the runner approves the plan on its own, so its tickets join the board without the owner pressing Approve. The plan holds for the owner, with the reason, when it needs them (an ADR, a question, a repeat, a refused approval). The thread keeps the whole conversation. Rules: [ADR 57](../adr/57-plant-and-build.md).

## Done when
- Pressing "Plant and build" on /planning or on an idea plate shows it on its way at once; at the runner's next pick the card is planted and the lead is queued on its thread.
- After the lead's reply, a plan with no ADR, no question and no merge is approved at the next pick, with no desk item and a notification; its thread says "Planted to build" and when it was approved.
- A plan that drafts an ADR (or asks a question, or merges, or whose approval is refused) waits on the desk as today, and its thread and desk item say why.
- A second message on the same thread waits for Approve as today.

## How to test
1. On /planning, plant "a test idea: the Planning page title says Planning room" with Plant and build. After the lead's reply, the card's page says it was approved on its own, its tickets are in the queue, nothing is on your desk.
2. Plant something that needs an ADR the same way: the reply waits on your desk, saying it holds for ADR N.

## Decisions
- **D1 The request.** A `plant` request's value gains `"build": true` (it implies `"ask": true`). `_plant` in `runner/requests.py` copies it into the `plan_message` value it queues (`{"text", "comments", "build": true}`); `planner.builds(value)` in `runner/planner.py` reads it, beside `planner.asks`. Idea plates send it the same way (`idea_vals` in `factory_dashboard/milestones.py` takes the mode).
- **D2 The brief.** `planner.prompt` adds one paragraph for a build message (text in `runner/prompts.py`): ADR 57 item 5's words.
- **D3 After the reply** (`run_planner` in `runner/planner_job.py`): for a build message whose reply is ok, the runner checks ADR 57 item 2's holds in this order: a note, a `merge` proposal, an `adr` proposal, a point with outcome `question`, no drafts on `plan/<card>`. None: it adds an `approve_plan` request (subject the thread, value `build`) and no owner item. One: the owner item as today, its text ending "· held for you: <reason>".
- **D4 The approval.** `_approve_plan` takes the value `build` as plain. Approved: the thread gets a runner line "Approved on its own: you planted it to build", and a notification. Refused: the owner item "The lead planned <card>; approving it on its own didn't go through: <reason>", and the plan waits for Approve.
- **D5 The page.** The thread's card head (`thread.html`, `#steps-note`) shows the "Planted to build" plate in place of "Nothing becomes a ticket until you approve it" once approved, and the "held for you" plate while it waits, read from the thread's messages (the runner's line from D4, the item from D3). Drawn as `.softfield/cards/f321-mockup/plant-and-build.html`.
- **Builds on:** `_plant`'s "ask" path, the `approve_plan` request and its checks, owner items, `notify`. **Makes removable:** nothing; it adds a value, not a mechanism.

## Before and after
- `/planning`
- `/milestones/f290-runner-loop-py-is-6-500`
- `/planning/f290`
