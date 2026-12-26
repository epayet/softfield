# Review: F277, A project's setup goes before every other job the runner could pick

- **Status:** review round 1 done on 2026-12-26; one small finding fixed by the review, one older gap suggested as a card; ready for your sign-off.

## Sign-off sheet

### In short
A project you start from the Projects page now gets its setup before any other work, wherever it stands in your order.
It matches the plan; there was no mock-up, as no page is drawn differently.

### 1. What changed
- A new project's setup goes before every project's fast lane, replies, reviews and tickets. Only a row you pressed Run this now on goes before it.
- When the runner picks up your new project, it starts nothing else first. In November, a reply queued in the same batch went before the setup.
- The Queue page lists the setup as row 1, in the Fast lane group, with the reason "a new project's setup goes before everything else".
- Your pause still holds a setup. It goes first after you resume.

### 2. How to test it yourself
1. While the factory works, send a message on any Softfield thread, then start a small new project from the Projects page.
2. Wait for the job in hand to end. The new project's setup is the next to start, before the lead answers your message.
3. Open Queue while it runs: the setup is row 1, under Fast lane, with its reason.
4. Archive the test project from the Projects page when you're done.

### 3. Done when, as of now
- **Met:** a setup in the second project runs before the first one's reply, starred reply, fast lane ticket and ordinary ticket (tests with two projects, through the real round).
- **Met:** Run this now still goes before a setup, the pause holds it, and one waiting for Claude's reset doesn't hold the other projects.
- **Met:** a project started in the middle of another project's turn has its setup run next. A refused one changes nothing.
- **Met:** the plan behind the Queue page lists the setup first, with its reason.
- **Your check:** the same on the real factory. No project is being set up now, so the live Queue page couldn't show it.

### 6. What next
- **Factory:**
  - Small fixes:
    > When I skip a new project's setup, or a reply in a project lower in my order, pass it over once, not until every ticket of the projects above it is done (`work_queue` in `runner/loop.py` clears a skip only when that same project starts another job).
    > When a lead ticket is blocked because it changed nothing, show the lead's own last message as the reason, on the desk, on the ticket's page and in the message to the planner, instead of only "the lead ticket changed nothing".
    > When I accept an ADR, have the lead check the tickets and plans already waiting against it and correct the ones it contradicts, so they aren't blocked weeks later when they run.
  - Simpler:
    > Simpler: in `runner/loop.py`, `project_round` repeats the same "give each project a turn, stop at the first that ran" loop for the setups, the fast lane, the starred replies, the queued jobs and the tickets: merge them into one helper, about 10 lines fewer.

### 8. How the work went
- The first try was blocked because the ticket went against ADR 54, which you accepted six days after the plan was drafted. Sonnet stopped in under 3 minutes and explained why. The reworked ticket passed at the first attempt.
- F301 and F303, reviewed just before this one, were also blocked or slowed by tickets written a month earlier. The third small fix above is for that.

### 9. What clogged the factory line
- The blocked try and its replan took about 5 minutes of Claude's time and $2.57. Fix: the same check of waiting tickets when an ADR is accepted.

<!-- runner report -->
<!-- /runner report -->
