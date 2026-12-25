# Review: F179, Sonnet as the lead on easy tickets: how it does, what it saves, in reports

- **Status:** review round 2 done on 2026-12-25; the four should-fix findings of round 1 are fixed, and nothing blocking or should-fix is open. Ready for sign-off.

## Sign-off sheet

### In short
The Agents page, every milestone review and the weekly report's brief now say how Sonnet does on the easy lead tickets, and what it saves: about $164 so far.
It matches its plan and its mock-up; the first weekly report to use it is still to come.

### 1. What changed
- The Agents page has "Lead tickets, by model": what Sonnet saved, a sentence and two bars that compare its cost with Opus's, and a row per model and difficulty with the review findings.
- "Who did what" on that page has a column for every kind of job, lead tickets and planning included.
- Each milestone review's numbers have "Lead tickets by model", with that milestone's saving and the project's to date. The weekly report's lead gets the week's split to write from.
- Matches the mock-up, with the numbers of today; "Merged" also says out of how many.

### 2. How to test it yourself
1. Open Agents, with softfield picked: "Lead tickets, by model" is under Efficiency and says about $164 saved by Sonnet, 59% less than Opus.
2. On your phone, the sentence sits under the amount and both bars show; swipe the table sideways and the page itself stays still.
3. In "Who did what", find the lead-ticket and planner columns.
4. Open the numbers of this review: "Lead tickets by model" has Sonnet's two tickets.
5. On Monday, read the weekly report: under What changed, it says how Sonnet did.

### 3. Done when, as of now
- **Met:** the Agents panel, as in the mock-up. The plan's 18 tickets and $21.8 were October's: it is now 202 tickets and about $164.
- **Met:** "Who did what" has the lead-ticket and planner columns.
- **Met:** a review's numbers have the table, the milestone's saving and the project's to date (tests).
- **Your check:** the weekly report. Its brief carries the split (tests), but no report has been written since; the next one is the first.

### 4. Decisions waiting for you
- **Keep Sonnet at difficulty 4 or below?** I recommend yes, and not widening it to 5. Of 202 tickets it merged 199, 194 of them first time, for $113.56 where Opus would have spent about $278. But its reviewed tickets draw 5.5 should-fix findings per 10, against 1.4 for Opus on easy tickets and 3.2 on hard ones, and 7 blocking ones in all. If you say nothing, it stays at 4. Opus's easy prices are mostly from October, so the saving is an estimate.

### 5. Decisions made along the way
- **A ticket the lead took over from a developer counts from the lead's first job on it.** Before, three of them counted as Opus's, with the cost of helping Qwen. *The review.*
- **A ticket set aside after a pass isn't merged, and one Opus had to finish isn't "first time".** With the line above, this took the saving from $182 to $164. *The review.*
- **What Opus would have spent counts merged tickets only.** An unmerged ticket's cost shows in Sonnet's dollars, not in the saving. *The lead, on f179-03.*
- **For the whole factory's week, each project's tickets are priced at its own Opus's rates, then added up.** *The lead, on f179-04.*
- **The longer bar fills the width.** If Sonnet ever costs more than Opus would have, the bars still compare and the sentence says "more". *The developer, on f179-09.*

### 6. What next
- **Factory:**
  - From this milestone:
    > On the Agents page, take what it cost to fix the review findings on Sonnet's lead tickets off its saving, so I see what Sonnet really saves.
    > On the Queue, mark a card whose work has begun but where nothing has merged for two weeks, so I can move it up or set it aside.
  - A small fix:
    > In `runner/report.py` and `runner/messages.py`, the session report and its commit message count a Sonnet developer ticket's tokens as the local model's, on my own GPU; count only the local agents' tickets there and name the others' apart.
  - Older code in the files it touched:
    > Simpler: in `factory_dashboard/agents.py`, `efficiency`, `agents_roles`, `by_kind_data` and `rating_data` each build the same project and milestone filter by hand; build it in one helper, about 15 lines less.
    > Simpler: `_usd` in `runner/report.py` and `usd` in `factory_dashboard/app.py` are the same function; keep one that both use, about 3 lines less.

### 7. Left for later
- Opus's prices include one easy ticket from before models were recorded. It moves one price by 3 cents, so it stays.
- The saving is 43 cents more than the difference between the two bars: Sonnet's three unmerged tickets are in its dollars but not in the saving.

### 8. How the work went
- The tests used tidy tickets with one job each. The real records have tickets taken over, set aside or merged by a second model, and every counting mistake was there. The new test copies those records.
- Two checkpoints passed the wrong owner rule, and a would-have that priced only one ticket per row. Sonnet found that second one itself on f179-03 and fixed it.
- The panel missed its mock-up when its ticket said only "as the mock-up". f179-09 named the mock-up's columns and words one by one, and Sonnet built it at the first attempt, for $0.62.

### 9. What clogged the factory line
- 3 h 44 min of Qwen attempts that failed, on f179-01, f179-02 and f179-07. Since F437, Sonnet takes such tickets while Claude has room.
- f179-03 was ready from 5 November and ran on 25 December, behind newer cards on the board. The Queue idea in 6 would have shown it.

<!-- runner report -->
<!-- /runner report -->
