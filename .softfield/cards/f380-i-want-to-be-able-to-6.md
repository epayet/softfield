# Milestone F380: Plant and build in the fast lane, from a Plant box that stays simple

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-25. Base: git tag `f380-i-want-to-be-able-to-6-start`. Report: [`.softfield/reviews/f380-i-want-to-be-able-to-6.md`](../reviews/f380-i-want-to-be-able-to-6.md).
> Planted by the owner on 2026-12-10.

## Notes
I want to be able to plant and build on fast lane so that it goes The fastest in. It's getting to be quite a few suboptions now, I wonder how to keep smooth ui

## Settled with the owner
- 2026-12-10: mock-up A (one selector, one send button). Just plant gets its own, calmer underline. The fast lane works under Ask the lead too: the lead answers it next, and the plan waits for the owner's Approve first.

## Expected outcome
In the Plant box the owner picks what happens next (Ask the lead, Build, Just plant), can switch on Fast lane under Ask or Build, and presses one send button that says what it will do. A fast-lane plant gets the next planning reply; built, it is approved on its own as "Approve and go first" and its tickets are the next work the runner takes; asked, its plan waits on the desk saying Approve first puts it in the lane. The box stays one column on a phone however many options join it.

## Done when
- On a phone, the owner types a note, taps Build, switches on Fast lane: the button reads "Plant and build · fast lane" with the lane's stripe, and the line under it explains that way only.
- The plant shows in Coming tagged "build · fast lane"; after the runner's pick its thread is starred and its reply is the next one the lead writes.
- The plan approved on its own leaves the card first on the board with `**Fast lane:** yes` in its header, and the thread's runner line says it went in the fast lane.
- A plan held for the owner (ADR 57 item 2) says on the desk that it was planted for the fast lane.
- Ask the lead with Fast lane on: the button reads "Plant and ask the lead · fast lane", the thread is starred, its reply is the next one written, and the desk item says Approve first puts it in the lane.
- Just plant's underline is a thin grey bar and its send button is outlined, not yellow; the lane switch is off and dashed under it.
- Ask the lead, Build without the lane, and Just plant send what they send today.
- On a review's idea plate, the owner switches on Fast lane and taps Build · fast lane: the card is planted, its reply comes next and its plan goes first on the board, as from the Plant box (f380-03).

## How to test
1. Open `/planning` on a phone, plant a small note with Build and Fast lane on.
2. Watch Coming tag it, the Factory now tile show its reply next, then the board put its card first with the lane's mark.
3. Plant another with Ask the lead: one tap after typing, as today.

## Decisions
- **D1. The rule** is [ADR 62](../adr/62-plant-and-build-in-the-fast-lane.md) (Proposed): it amends ADR 57 item 6 for fast-lane plants only. Nothing is built before the owner accepts it.
- **D2. The plant value.** The Plant box's `plant` request value gains `lane: true`, sent with `ask: true` or `build: true`. `_plant` (`runner/requests.py`) copies it into the `plan_message` words beside `build` (`planner.BUILD`); a new `planner.lanes(value)` reads it as `planner.builds` does. A `lane` with neither plants a seed as today, and its result line says the lane was left out: never refused.
- **D3. The reply goes first.** At planting, a lane plant (asked or built) stars its thread through F333's store (`planner_threads.starred`, f333-01), so `dispatch.plan` puts its reply before the other planning replies. No new sort key. f380-01 waits for f333-01.
- **D4. The approval.** In `runner/planner_job.py`, a build reply that isn't held queues `approve_plan` with the new value `build-first` (`requests.BUILD_FIRST`) for a lane plant, `build` otherwise. `_approve_plan` maps `build-first` to `_built(..., first=True)`, which approves with `FIRST` (F224's path: header mark, board first, `_goes_first`); the thread's runner line becomes `BUILT` plus "; in the fast lane". F350's board mark still matches, as the line still starts with `BUILT`. A held built plan's desk item, and an asked lane plan's "your answers are wanted" item, add "You planted it for the fast lane: Approve first puts it there." Plain Approve is unchanged (last in line): the owner chooses at the approval.
- **D5. The box** (`factory_dashboard/templates/planning.html`, picture `.softfield/cards/f380-mockup/plant-box.html`, Proposed A): a "Then" selector of three segments (Ask the lead, Build, Just plant; Ask chosen each time the box is drawn), each with its own underline when chosen: a 4 px `--hazard` bar for Ask, the 6 px `--stripe` for Build, a 2 px `--ink-2` bar for Just plant (calmer, no yellow: nothing runs; not green, which means "good" on every page). An options row of switches (Fast lane, working under Ask and Build, dashed and off under Just plant; F268's "Add a file" joins this row), and one send button whose words follow the choice: `btn go` for Ask and Build, an outlined calm button in `--ink-2` for Just plant, and `btn first` with its striped `<i>` when the lane is on. The three-sentence hint becomes one line for the chosen way. The fast lane's black-and-yellow stripe, today written out in `.fast-lane::before` and `.btn.first i`, becomes the token `--lane-stripe`, and both use it. Nothing is remembered between plants: Build and the lane spend work unseen, so each starts off.
- **D6. Coming says the way.** A waiting plant's row in Coming (`factory_dashboard/coming.py`, `DeskItem`) carries `way`: "build", "build · fast lane" or "ask · fast lane" from its value, shown as a striped tag; plain Ask and Just plant show none.
- **D7. Out of scope (until D8):** review idea plates kept their buttons in f380-01 and f380-02.
- **D8. The lane on idea plates** (owner, 2026-12-17: "missing the plant and build on the fast lane", picture `.softfield/cards/f380-mockup/idea-plate.html`, Proposed A). Each plantable plate (`factory_dashboard/templates/_partials/idea.html`, drawn by the review, the milestone page's sheet and the weekly report) gets the Plant box's `.opt` Fast lane switch, off as drawn. On, Plant and ask the lead and Plant and build become "Ask · fast lane" and "Build · fast lane" in `.btn.first`, Plant is disabled, Edit first stays. `ideaSendWords` (`factory_dashboard/static/idea.js`) adds `lane: true` to a value with `ask: true` when the switch is on; `idea_vals` and `runner/` are unchanged, since `_plant` (`runner/requests.py`) already reads `lane` on any plant (ADR 62, accepted 2026-12-10). Not chosen: B, a fifth "Build · fast lane" button (one tap, but no ask in the lane, and five buttons wrap to four rows on a phone on every plate). Not covered: the single "Plant and ask the lead to fix it" / "…for a stack" buttons on `/projects` (`app_row.html`, `projects.html`): they stay as they are.
- **Builds on (D8):** the `.opt` switch and `.btn.first` from f380-02, `lane` from f380-01. **Makes removable:** nothing.
- **Builds on:** ADR 57's build path (`_built`, `planner.builds`), F224's `FIRST` approval, F333's star, the existing `.btn.first` look. **Makes removable:** the three plant buttons and their `ask`/`dataset.build` juggling in the form (replaced by the selector in f380-02, same ticket), and the two written-out copies of the lane stripe (replaced by `--lane-stripe`, same ticket).

## Tickets
| Ticket | Agent | Decisions | Waits for |
|---|---|---|---|
| f380-01-lane-plant-goes-first | lead | D2, D3, D4 | f333-01 |
| f380-02-plant-box-one-send | developer | D5, D6 | 01 |
| f380-03-lane-on-idea-plates | developer | D8 | (01 and 02 are on main) |

## Before and after
- `/planning`
- `/board`
- `/milestones/f403-lead-suggested-this-a-milestone-counts`
- `/reports`

## Later
- A fast lane on the `/projects` page's "Plant and ask the lead to fix it" button, if a broken app ever needs it.
