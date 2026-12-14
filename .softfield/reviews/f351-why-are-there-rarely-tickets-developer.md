# Review: F351, Check the difficulty scale against what tickets really took

- **Status:** done, signed off by the owner on 2026-12-14.

**Status:** round 1 done, ready for your sign-off: both should-fix findings were fixed by the review.

### 1. What changed
- When the planner scores tickets, it now sees how earlier scores turned out. Its "Where the work stands" ends with "How the scores played out (last 60 days)": Qwen's first-attempt pass rate per difficulty band, and for lead tickets who took most of them and the dollars per ticket.
- If no job in those 60 days has a score, that part is one line saying so.
- `task-writing.md` now says what the number decides: on a lead ticket, Sonnet up to 4 (about $0.45) and Opus from 5 (about $3.20); on a developer ticket nothing at run time, only whether to split. It no longer asks the review for the `difficulty_corrected:` fix that reviews never made.

### 2. How to test it yourself
1. In the Planning room, on any card's thread, ask: "How did the difficulty scores play out?"
2. The reply should quote that day's bands, for example a Qwen rate for "1–2", "3" and "4", and a "Lead:" row with "5–6 Opus" at about $3 a ticket.
3. Ask it to score a ticket at the 4/5 line: it should give the cost as the reason, citing those lines.

### 3. Done when, as of now
- **Met:** a planner job's "Where the work stands" ends with "How the scores played out", at most 3 lines, counted from the metrics database over the last 60 days (tests, including one that runs a real planner job).
- **Met:** with no scored job in the 60 days, that part is one line, "no job in them." When there are jobs but none merged, it shows their 0% rates and doesn't hide them.
- **Met:** `task-writing.md`'s Difficulty section says what the number decides, with the 4/5 cost, and the sentence asking the review to set `difficulty_corrected:` is gone.
- **Your check:** read the lines in a real planner reply (step 1 above).

### 5. Decisions made along the way
- **The score checked is `difficulty` as written, never `difficulty_corrected`.** The point is to show the planner its own scores. The ratings, by contrast, use the corrected one. *Lead, f351-01-rescore-thirty.*
- **A lead band's dollars count every job on its tickets, parked and failed ones too, and the band names the agent on most of its tickets.** That makes a band's price what a score of that number really cost. Mixed bands, such as Opus taking 5 of 39 tickets at 4, lift the price shown next to "Sonnet". *Lead, f351-01-rescore-thirty.*
- **Qwen's first attempts are counted by the same rule as its rating, which is now one shared check.** The first draft copied that rule. *The review.*

### 6. What next
- **Factory:**
  > In the planner's "How the scores played out", give each lead band's dollars per ticket for each agent that took it, so a 4 that went to Opus doesn't lift what a 4 on Sonnet seems to cost.
  > Show the same "How the scores played out" bands on the Agents page beside each agent's rating, so I can watch whether the 4/5 line still pays without asking the planner.

### 7. Left for later
- `task-format.md` still describes `difficulty_corrected:` as "set by the lead at review". D3 keeps the field, and one review did set it (F123), so the line stays until the field goes.

### 8. How the work went
- Both tickets went to Sonnet and passed first time, for $0.65 in about 9 minutes. The review's only real fix was a copied rule, the kind of copy the "one rule, one place" preference exists to catch.

<!-- runner report -->
<!-- /runner report -->
