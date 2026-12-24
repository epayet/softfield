# Review: F420, Pause stops the job in hand within seconds, and Resume goes on with it

- **Status:** reviewed in two rounds on 2026-12-24; nothing open, ready for your sign-off.

## Sign-off sheet

### In short
Pause now stops the running job, keeps its work and leaves main clean; Resume goes on with the same job.
It does what the plan says (it had no mock-up); a real pause is still to be tried.

### 1. What changed
- ⏸ stops the job in hand, whichever project it is in: a developer's attempt, a lead ticket, a reply or a review. The bar says "Pausing: stopping …" at the tap.
- After Resume, what you sent meanwhile is applied first. Then the job goes on at its own place, with the same attempt number and in the same conversation, the local model's included.
- The runner looks for Pause, Skip and Run this now every 5 seconds, not every 30. A project's own Pause stops only that project's job.
- A job you stop no longer lowers an agent's rating, nor counts as an attempt on the milestone, Reports and Agents pages. Its time and money still count.

### 2. How to test it yourself
1. While a developer's ticket runs, press ⏸ on your phone: the bar says at once "Pausing: stopping" and the ticket's name.
2. Within about half a minute it says "Paused by you since …". Nothing of any project runs.
3. Send a message on a card, then press ▶. The message is taken first; then the same ticket is back with the same attempt number.
4. Open that ticket's two jobs in Jobs: the first is noted "paused by you".
5. Do the same during a lead ticket or a review.

### 3. Done when, as of now
- **Met:** the bar's words at the tap and once paused, with main clean (tests).
- **Met:** the same ticket goes on, with the same attempt number, in the same conversation, and its rating doesn't drop for the stop (tests).
- **Met:** a lead ticket and a review go on in their Claude session (tests).
- **Met:** a stopped job is no attempt on the milestone, Reports and Agents pages either (tests; skipped and interrupted jobs in the live database follow the same rule).
- **Your check:** a real pause. Nobody has pressed Pause since this was merged, so the half minute is measured in tests only.

### 5. Decisions made along the way
- **During Copilot's pre-review the bar says "Pausing after pre-review …".** It said "stopping", but a pre-review is never cut. *The review.*
- **A job waiting for Claude's limit stops too.** The plan named only a passing error and an expired login. *The lead, on f420-02.*
- **While paused, Claude's windows aren't checked.** That check is a small Claude job, and nothing starts during a pause. *The lead, on f420-02.*
- **A ticket edited during the pause starts a new conversation.** The old one was told the old words; its files are kept either way. *The lead, on f420-04.*
- **Past numbers change a little too.** The pages count from the jobs, so 25 older attempts that were skipped or interrupted no longer count. The week of 14 December now shows 114 attempts where its written report says 115. *The lead, on f420-05.*

### 6. What next
- **Factory:**
  > Simpler: `take_switches` in `runner/requests.py` still takes a pause and a resume of its own project during a wait, though `take_pauses` now takes every project's; leave it the reserve switches only, and drop the save-and-restore of the pause around it in `apply_owner_requests` (`runner/loop.py`), about 10 lines less.
  > Simpler: `lead_split` in `factory_dashboard/queries.py` asks the database for each ticket's jobs several times over; read them once with `_by_ticket` and work from that, about 20 lines less.
  > While I'm paused, show on the bar or the Queue page which job goes on when I press Resume, with its attempt number, so I can see nothing was lost.

### 7. Left for later
- A stopped local attempt may take 5 to 9 minutes to read its long conversation again (an estimate from one trial). Watch the first few before changing anything.
- A stopped Claude job's cost is still missing from its row; F416's review already suggests that card.

### 8. How the work went
- All five tickets were the lead's and passed at the first attempt, for $14.23. The pause itself was over half of it ($8.29).
- The first ticket named four places to fix for "not an attempt", and only those four were fixed. The milestone, Reports and Agents pages count attempts with no list of notes to find, so a search for the old lists missed them and it took a fifth ticket.
  > When a card changes what counts as an attempt, a merge or a finding, the lead's ticket lists every place that counts it, found by searching for the count and not only for the old rule (`runner/instructions/task-writing.md`).
- Your rule about showing requests at once says they can take most of an hour to reach the runner. That is no longer true of three of them.
  > Change (softfield): Show what the owner asked for at once → **Show what the owner asked for at once** (owner, 2026-10-07): a plant, a message, a pause or any request shows the moment it is made, marked as on its way (a dashed orange edge), wherever its result will appear (the desk, the queue, the thread), and stops being editable. Pause, Skip and Run this now reach the runner within seconds; every other request waits for its next pick, which can be most of an hour away.

<!-- runner report -->
<!-- /runner report -->
