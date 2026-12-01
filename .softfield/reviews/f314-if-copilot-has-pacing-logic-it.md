# Review: F314, Copilot's month meter shows its pace, like Claude's week

**Status:** round 1 done, no open findings; ready for sign-off.

### 1. What changed
- On the Overview, Copilot's month meter now has the dashed yellow post at today's pace, a striped stretch when it is over, the hatched ghost and an "at this rate" line, just like Claude's week.
- Over its pace, one line under the meter says when Copilot may read a finished milestone again (it still stands in for Claude's checkpoints); in the month's last days it says "last days: Copilot may use the whole month". No plate: Copilot holds back no ticket.
- The legend says what the post and the stripe mean for each agent.
- Matches the mock-up (the live month is in its last days, so the pictures show the ghost, "at this rate" and the last-days line; the post and the stripe show only in the tests).

### 2. How to test it yourself
1. After Copilot's next reading of the new month, open the Overview on your phone: Copilot's month has a dashed yellow post near the start of the bar, "on pace · today's N%" and "at this rate: lasts to the reset…".
2. Open it on a wide screen too: the post, the ghost and the words sit where they do under Claude's week.
3. Check that Claude's two meters and their "Over pace" plate look as before.
4. Open Planning: its week meter looks as before.
5. Open "How to read the allowance": the post and stripe lines each say what they mean on Claude's week and on Copilot's month.

### 3. Done when, as of now
- **Met:** with a fresh reading, the post sits on the runner's pace line, with the ghost and "at this rate" (tests; the ghost and the line show on the live page too).
- **Met:** past the post, a striped stretch and one "Over pace" line saying when milestone readings may run again (tests, with the exact time).
- **Met:** in the last 10%, no post and "last days: Copilot may use the whole month" (on the live page today).
- **Your check:** Claude's meters and the Planning page look as before on your phone (the tests and the wide pictures say so).

### 5. Decisions made along the way
- **With no pace line, Copilot's meter shows no post at all, rather than "on pace" with an empty number.** That case can't come from a real reading; if it ever did, saying nothing beats a blank. *The review.*
- **A one-line phone rule keeps the "Over pace" line on its own row without the "·" before it.** The phone joins the small words with "·", which read wrongly before a sentence. *The lead, on f314-02.*

### 6. What next
- **Factory:**
  > When Copilot's month is over its pace, a finished milestone waiting for its review should say on the queue "Copilot's reading waits for its pace until about …", so I see why it waits where it waits.
  > When a local developer has failed a ticket twice while Claude is out for days, let Copilot write the direction note, so the ticket doesn't wait for Claude's week.

### 8. How the work went
- The local model stopped "no edit after 20 min" on half its attempts (3 of 6) and made its edits only once Claude's direction note gave it the shape to copy; the escalation on f314-02 then had to finish a macro change done halfway (the post was still passed Claude's week pace for every meter). The developer notes now say to find every call of a shared macro before changing it.
- The review cut about 150 lines from the milestone's own code and tests: the developer wrote each case of `copilot_pace` and each test out in full instead of sharing one path and one helper.

### 9. What clogged the factory line
- f314-01 waited 3.5 days (27 Nov 08:58 to 30 Nov 22:04) for Claude's direction note while Claude was out: the second quoted Factory line above would let Copilot write it.
- Three 20-minute attempts ended with no edit at all (an hour of the local model on both tickets).

<!-- runner report -->
<!-- /runner report -->
