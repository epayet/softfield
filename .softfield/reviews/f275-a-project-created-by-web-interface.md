# Review: F275, A project started from the Projects page goes first, not last

- **Status:** reviewed in one round on 2026-12-24; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
A project you start from the Projects page is now #1 as soon as the runner makes its folder, with nothing to drag or send.
It does what the plan and the mock-up say; no project has been started for real since the last part was merged.

### 1. What changed
- Press "Start it" and the new project's dashed plate shows at the top of the list, not at its foot.
- At the runner's next pick the project becomes #1, and every other project moves down one place.
- If you send a new order of the projects while the new one is still on its way, it stays first.
- A project added from a terminal still goes last, and a forgotten one that comes back keeps its old place.

Matches the mock-up in the code and the tests. The after pictures don't show it: no new project was waiting when they were taken.

### 2. How to test it yourself
1. On your phone, open Projects and note which project is #1.
2. Under "Start a project", write a small idea and press "Start it": its dashed plate is at the top of the list.
3. After the runner's next pick, the new project is #1 and the one you noted is #2.

### 3. Done when, as of now
- **Met:** the dashed plate is at the top, both at the press and after a reload (tests).
- **Met:** the new project is #1 and the others keep their order, one place down (tests).
- **Met:** a project added from a terminal still comes last (tests).
- **Your check:** the same on your phone with a real new project.

### 5. Decisions made along the way
- **While a sent order waits, the page draws the new project first too.** The page had its own copy of the old rule and would have drawn it last until the runner took the order. The page and the runner now share one rule. *The review.*

### 6. What next
- **Factory:**
  > When I unarchive a project, let me choose to bring it back first instead of last, as a project I start from the Projects page now goes first.

### 7. Left for later
- A Projects page left open since before a project was started, and used to send an order after its setup is finished, still puts that project last. It takes an old tab, so no fix is planned.

### 8. How the work went
- The page's half was merged on 21 November and the runner's half on 24 December. In between, the plate showed at the top but the project was still registered last: squash-coach, started on 23 December, was followed nine minutes later by an order you sent with it first.
  > When one ticket of a card has merged and what it shows on a page is only true once another ticket merges, the planner makes the page's ticket depend on the other one (`runner/instructions/task-writing.md`).
- The rule for an order that leaves a project out was written twice, in the runner and on the page, and the ticket named only the runner's.

### 9. What clogged the factory line
- The runner's ticket (f275-01) took under 3 minutes to build and was merged 33 days after the page's. The dependency suggested under 8 would have kept the two halves together.

<!-- runner report -->
<!-- /runner report -->
