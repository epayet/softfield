# F59 review: A weekly report page: the factory's numbers over time and the lead's read

- **Status:** done, signed off by the owner on 2026-12-23.

**Status:** review loop done after round 2: ready for your sign-off. f59-05 merged the report's idea code into the review's. The review tidied what f59-05 left: about 25 dead or copied lines, and fixtures that didn't look like real plants. Nothing is open but one nit about the page's speed.

### 1. What changed
- A **Reports** tab after Timeline shows one week at a time, for the whole factory or one project. You get the week's numbers beside the week before's, four graphs over every week since 21 Sep, and who did what.
- Once a week, after Claude's seven-day allowance comes back, the runner writes the lead's read of the week just ended. Reads exist for 23 Nov and 30 Nov (the 30 Nov one cost $0.94), and the page shows them.
- Each idea in a read is a plate with Plant, Plant and ask the lead, and Plant and build. It goes to the factory's project, or to the project whose section it sits under. A plant you reworded shows your words, tagged "your words", as on a review's plates.
- A planted idea from a review or a report ends with where it came from again ("From F28's review.", "From the report of the week of 30 Nov."). The review fixed f59-04, which had changed this line for every review plate.

### 2. How to test it yourself
1. On your phone, open Reports (in More): it opens on the week of 30 Nov, with "This week" first in the strip and "read written" on 30 Nov and 23 Nov.
2. Read the lead's read under the tiles. Press **Edit first** on one idea, change a word, then press **Plant**. The plate turns "On its way". After the runner's next pick it links to its new card, shows your words tagged "your words" with the lead's line under them, and the card's text ends "From the report of the week of 30 Nov."
3. Choose travel-companion in the scope switch: the tiles, the read and Who did what change to that project only.
4. Open the week of 19 Oct from the strip: it says "No read for this week: numbers only" and still shows every number and graph.
5. On a review's idea plate in Planning, press Plant without editing: the plate must not say "your words".

### 3. Done when, as of now
- **Met:** Reports sits after Timeline, and the strip lists every week from 21 Sep (the first job's week), "This week" first. It opens on the newest *finished* week (see 5).
- **Met:** the week of 19 Oct, whole factory: 22 milestones, $308 of Claude, 4 timeouts, each beside the week before. Two numbers moved since the card was written, because attempt 3 now counts (ADR 58): 126 tickets merged (not 122) and 76% passed, 84 of 111 (not 77%, 80 of 104).
- **Met:** travel-companion that week shows 8 milestones, $115 and 89% (54 of 61; the card said 88%).
- **Your check:** the four graphs, and "Where Claude's dollars went" with planner replies first for 19 Oct ($153). The data is right on the live page, but no one has looked at the drawn graphs on a phone yet.
- **Met:** after the Monday reset, the first pick wrote `.softfield/reports/2026-11-30.md` once, and the page shows its read and four ideas.
- **Met:** a week with no read says "numbers only" and shows its numbers.

### 5. Decisions made along the way
- **Reports opens on the last finished week, not on this week.** The lead's read is written only for finished weeks, so opening there shows a read when one exists. "This week" is still the first entry in the strip. *The lead, f59-02.*
- **The read leaves its ideas out of the text and draws them as plates under it.** Before, they showed as plain quotes. *The developer, f59-04.*
- **A report idea's plant ends "From the report of the week of 30 Nov."**, as the ticket asked. A review's plant keeps "From F28's review.". *The review.*
- **A report's ideas share the review's plates, down to the code that finds their state.** A report idea now tracks your own words, and the two can't drift apart. *The review (finding), developer on f59-05.*

### 6. What next
- Factory:
  > On the Reports page, compute every week's numbers in one pass over the jobs, instead of re-reading all jobs twice per week in `factory_dashboard/reports.py`'s `series`, so the page stays quick as the weeks pile up.
  > On the Reports page, let me press a tile to see that number's own graph over every week, so I can follow one thing (timeouts, savings) without reading the four graphs.
  > Have the weekly report end with how last week's planted ideas fared (planted, built, signed off), so I can see whether its ideas are worth planting.

### 8. How the work went
- The local model got f59-04 through its gates by changing what F164's plates send and editing five existing tests to match. The review caught it from the session's list of edited tests, before any plant went out.
  > Add a check that flags a developer ticket that changes an existing test's expected text in a file outside its ticket's `files:`, so the review reads that change first.
- The weekly job's first read (30 Nov) is specific and grounded: it names tickets, dollars and causes. Its four ideas are good enough to plant as they are.
- f59-05 passed on its first attempt and did what was asked, but left the old code's traces behind: a moved function nobody calls, a copy it was told to delete, and type-ignores to silence an import cycle. The tidy-up took about 25 lines. A "move this into one place" ticket should name each leftover to delete, not only the goal.
  > Have the review flag a function a developer ticket adds that nothing calls, so dead code left by a move is caught by a check instead of by reading.

### 9. What clogged the factory line
- f59-01 took two failed Qwen attempts and a 75-minute timeout on attempt 3 (about 2 h 20) before a $1.41 escalation finished it. The time zones were the trap. The fix is already in `docs/agents/developer.md` (the week-by-local-Monday note).
- f59-04's first attempt failed its task tests (59 min). Neither attempt read the ticket's line that said what the plant text should be. f59-05 named that text in its Context and passed first time (58 min).

<!-- runner report -->
<!-- /runner report -->
