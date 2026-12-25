# Review: F437, Claude takes developer tickets while its week has room to spare

- **Status:** review round 1 done on 2026-12-25; two findings, both fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
When Claude's week is 15 points or more behind its pace, Sonnet takes the developer tickets, and Qwen has them back once it catches up.
It matches the plan and both mock-ups, and it is already on: 33 points of room at 13:49 today.

### 1. What changed
- With room to spare, a developer ticket's first two attempts go to Sonnet, even with lead tickets ready. The board's order stays yours.
- A green "Room to spare" plate says so under Claude's week, on the Overview and the Planning page, with the points left. The Queue's sentence says it too.
- Every meter under its pace now has thin green stripes up to a green flag at today's pace, also with "keep board order" on. Copilot's month and the History's meters do the same.
- Over the pace nothing changes: yellow flag, yellow stripes. Matches the mock-up.

### 2. How to test it yourself
1. Open the Overview on your phone: Claude's week has green stripes up to a green flag, and the "Room to spare" plate under it.
2. Pull "keep board order" on Claude's week: the stripes, the flag and the plate stay.
3. Open Planning: the lead's window shows the same meter and the same plate.
4. In the History, open "When it was picked" on a job from today: its week meter has the green stripes too.
5. When the next developer ticket starts, open its job: Sonnet has it, and the reason says "as Claude has room".

### 3. Done when, as of now
- **Met:** 15 points or more under the pace, a first attempt runs on Sonnet with lead tickets ready. f437-03 did today, at 33 points.
- **Met:** closer to the pace, or past the 5-hour window's mark, Qwen takes it (tests). With that window's "keep board order" on, only its real limit counts.
- **Met:** the board's order is the same either way (tests, with a lead ticket first and a developer ticket first).
- **Met:** both pages say "Room to spare" while it is on.
- **Met:** green stripes up to a green flag under the pace, with the lever on too (tests read the colours in a browser).
- **Your check:** the week catching up by itself. It hasn't come back within 15 points since this was merged, so that rests on the tests.

### 5. Decisions made along the way
- **The plate goes away while a queued job waits for Claude's limit or its login.** The ticket left those jobs out of the page's question, so the plate could promise Sonnet while the runner used Qwen. *The review.*
- **If every agent on the last attempt's list has refused a ticket, it goes back to the usual developers.** The plan didn't say; otherwise the attempt would have had nobody to take it. *The lead, on f437-01.*
- **The Queue's sentence speaks of room only when your board's order is what drives.** A pause, a limit, the 5-hour mark or the fast lane is said first. *The lead, on f437-01.*

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: in `factory_dashboard/overview.py`, `claude_pace` builds Claude's week by hand (its reserve, its rests) where `claude_room` below it asks the runner's `_claude_windows_from`; read the state, the readings and the refusals once for both, about 8 lines less.
    > Simpler: in `factory_dashboard/templates/_partials/allowance_bar.html`, `pace_plate` has the same "lead tickets wait until about" plate twice, and the second, for a week under its pace yet at its limit, can never show; drop it, 2 lines less.
  - A feature idea:
    > In the weekly report, say how many developer tickets Claude took because it had room, what they cost, and how much of Claude's week was still unused at the reset, so I can see whether 15 points is the right line.

### 8. How the work went
- The rule worked on its own milestone: with room, Sonnet built f437-03 in 9 minutes for $0.82, at the first attempt.
- The one real fault came from the ticket, not the developer: it said to ask the runner's question without the queued jobs. The checkpoint read the same lines and passed them.
  > Remember (engineering): When a page repeats an answer another part of the system gives, it calls the same function with all the same inputs; one input left out makes the page say something that isn't happening.

### 9. What clogged the factory line
- 2 h 45 min of Qwen attempts that failed on f437-02 and f436-02, started while Claude was out of its 5-hour window. f437-02 spanned two pages, which Qwen rarely passes: bug-57, already ready, sends such a ticket to the lead.

<!-- runner report -->
<!-- /runner report -->
