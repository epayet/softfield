# Review: F386, a queued job's row says why it goes where it goes

- **Status:** review round 1 done, waiting for the owner's sign-off.

### 1. What changed
- On the queue page, a queued job's Why here now says the rule that puts it there: your conversations go before every ticket, a ticket's own work goes before the tickets, or queued jobs go before the tickets; in the fast lane it starts "fast lane, ".
- The folded row keeps saying what the job is ("your message on F180", "F386's tickets are all done") before that rule, in Working now too (fixed in review).

### 2. How to test it yourself
1. On your phone, open the queue while a reply of yours is queued: its folded row reads "your message on …", then "your conversations go before every ticket; only the fast lane goes first".
2. Open that row: What says "your message on …", Why here says the rule.
3. When a ticket escalates, open its escalation's row: Why here reads "a ticket's own work goes before the tickets".
4. During a review (like this one), Working now reads "F…'s tickets are all done … queued jobs go before the tickets".

### 3. Done when, as of now
- **Met:** a planner or setup row's Why here reads "your conversations go before every ticket; only the fast lane goes first".
- **Met:** an escalation or last attempt reads "a ticket's own work goes before the tickets"; a checkpoint, report or review reads "queued jobs go before the tickets" (the live queue shows it on this review's row).
- **Met:** a queued job in the fast lane starts with "fast lane, " (tested; no lane job on the live queue today).
- **Met:** What is unchanged, and now shows in the folded row too.

### 5. Decisions made along the way
- **The dry run (`softfield plan`) keeps printing a job's own reason, not the rule.** In a terminal the job's own words say more than the rule, which the headings already give. *Lead, on f386-01.*
- **A job's folded row shows its What before the rule, once.** The ticket said the page needed no change, but the folded row showed only the reason, so every planner row folded to the same sentence; a line whose title is its reason (the pre-review) shows it once. *The review.*

### 6. What next
- **Factory:**
  > The queue's "Jobs" heading says only "go before any ticket"; make it say the three rules in short (your conversations, a ticket's own work, then the other jobs) so the order reads without opening a row.

### 8. How the work went
- The ticket said the queue page "needs no change", but the page shows the reason in two places, folded and opened; only the opened one was meant. The dashboard's fixtures still built job lines the old way, so its tests didn't notice. The review read the live page, saw it, and fixed both.
  > Add to the lead's ticket-writing rules that a ticket giving a stored field a new meaning lists every page that shows that field, and those pages' test fixtures, in its files and tests.

<!-- runner report -->
<!-- /runner report -->
