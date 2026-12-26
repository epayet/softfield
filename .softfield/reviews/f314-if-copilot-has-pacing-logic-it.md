# Review: F314, Copilot's month meter shows its pace, like Claude's week

- **Status:** done, signed off by the owner on 2026-12-26.

**Status:** reviewed again after your messages of 1 December, no open findings; ready for sign-off.

### In short
Copilot's month on the Overview shows its pace as Claude's week does, and now says so when Copilot ran but its usage couldn't be read.
It matches its plan and mock-up, apart from the green under-pace look F437 gave both meters since.

### This round
**"It says there hasn't been any copilot reading on overview but i'm sure there's been some copilots calls, is it broken?"** (1 December)

- **What changed:** it was broken: seven Copilot jobs ran that day with no reading. In that case the meter now says "Copilot ran 7 times since, but its usage couldn't be read" instead of "reset since, no new reading".
- **How to test it:** you can't without breaking gh again; tests cover it. Today's meter should show the reading of 19 December with no such warning, because Copilot hasn't run since.
- **Tickets:** f314-05, f314-06, and this review's fixes.

**"There was an issue with my gh command, should be back now. Replan accordingly"** (1 December)

- **What changed:** the search for the cause was dropped from the plan. Every Copilot job since 21:34 that day has a reading. If a read fails again, the run's report says why, for example "Copilot's month wasn't read: gh exited 4".
- **How to test it:** step 1 below: the month has a percentage and the time it was read.
- **Ticket:** f314-04.

### 1. What changed
- On the Overview, Copilot's month has a dashed post at today's pace, a hatched stretch for where it will be at the reset and an "at this rate" line, like Claude's week. Past the post, the stretch is striped yellow.
- Over its pace, one line says when Copilot may read a finished milestone again (it still stands in for Claude's checkpoints). In the last days it says "last days: Copilot may use the whole month".
- When Copilot ran but its usage couldn't be read, the meter says how many times, and the run's report says why.
- Matches the mock-up, except what F437 changed later: under the pace, the post is green with thin green stripes, and the words are "under pace". Those stripes make the hatched stretch hard to see.

### 2. How to test it yourself
1. Open the Overview on your phone: Copilot's month shows its percentage, when it was read, "under pace · today's N%" and "at this rate: lasts to the reset…".
2. Open it on a wide screen: the post and the words sit where they do under Claude's week.
3. From about 29 December, look again: the post is gone and the line says "last days: Copilot may use the whole month".
4. Open "How to read the allowance": the post and yellow stripe lines say what they mean on Claude's week and on Copilot's month.
5. Open Planning: Claude's two meters read the same as on the Overview.

### 3. Done when, as of now
- **Met:** with a fresh reading, the post sits on the runner's pace line, with "at this rate" (on the live page: 40% used, today's pace 96%, about 70% by the reset). The hatched stretch is drawn, but faint under the green stripes.
- **Met:** past the post, a striped stretch and one "Over pace" line saying when milestone readings may run again (in tests; it has not happened for real).
- **Met:** in the last 10%, no post and "last days: Copilot may use the whole month" (tests, and the live page at the end of November).
- **Your check:** Claude's meters and the Planning page read well on your phone. F314 left them alone; F437 has changed their look since.

### 5. Decisions made along the way
- **When Copilot ran unread, the meter keeps the last percentage and the post, but drops "at this rate".** The runner still goes by that reading, while a forecast from an outdated one would mislead. The other option was to keep the forecast, as f314-06 had it. *The review.*
- **A Copilot job still running doesn't count as unread.** Its usage is only read when it ends, so the warning would have shown during every job. *The review.*
- **With no pace line, Copilot's meter shows no post, rather than an empty number.** That can't come from a real reading. *The review, first round.*
- **On a phone, the "Over pace" line sits on its own row without the "·" before it.** The dot read wrongly before a sentence. *The lead, on f314-02.*

### 6. What next
- **Factory:**
  > On the allowance meters, the hatched stretch for "where it will be at the reset" can hardly be seen under the thin green under-pace stripes (dashboard.css): make its end visible, on Claude's week and on Copilot's month.

  > When Copilot's month couldn't be read, the meter on the Overview should also say why (for example "gh exited 4"), so I know what to fix without opening the run's report.

  > When Copilot's month is over its pace, a finished milestone waiting for its review should say on the queue "Copilot's reading waits for its pace until about …", so I see why it waits where it waits.

  > Simpler: in tests/factory_dashboard/test_overview.py, `copilot_reading` and `copilot_pace_client` repeat `allowance_at`: build Copilot's readings through it, which saves about 20 lines.

### 7. Left for later
- A benchmark replay by Copilot doesn't note why its month couldn't be read; the meter still says it ran unread. Not worth a run.

### 8. How the work went
- f314-05's first version warned after every good reading, because a job's reading is saved a few milliseconds before the job ends and the test's times were hours apart. Claude's checkpoint caught it; the tests now use times like the real ones.
- f314-06 then fixed that without a test for it, and its warning still showed while a Copilot job ran. This review fixed both.
- In the first round, half the local model's attempts (3 of 6) stopped after 20 minutes with no edit; Claude's direction note got f314-01 through, and f314-02 went to Claude.

### 9. What clogged the factory line
- f314-01 waited 3.5 days (27 to 30 November) for a direction note while Claude was out. Copilot has written such notes since December, so this wait is fixed.
- Three 20-minute attempts in the first round ended with no edit: an hour of the local model.

<!-- runner report -->
<!-- /runner report -->
