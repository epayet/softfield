# Review: F62, a review on Now says which card it reviews

- **Status:** reviewed (round 2), ready for your sign-off. Every fix ticket has merged; the review made the last small clean-ups itself.

## Sign-off sheet

### 1. What changed
- While a review, a planner reply or a checkpoint runs, the factory names its card wherever it shows that job: Now shows a plate with the key (e.g. F62) linking to the card, plus its title and one line on what the job does; the top bar reads "Running: softfield · review F62".
- The Projects page's Now reads "review F62 · <the card's title>", linked to that project's planning page. In the Jobs list, the Ticket column shows the linked card key (F62, F395) instead of "–". In the Planning room, a message waiting behind a reply reads "after F158's reply" or "after review F158".
- A developer job with a ticket, and a job with no card (a probe), look as before.

### 2. How to test it yourself
1. On your phone, open the Overview while a review or a planner reply runs (one runs at every reply in the Planning room).
2. Check the top bar reads "Running: softfield · review F…" (or "planner F…"), and Now shows the card's plate, title and its one line. Tap the plate: it opens the card's planning page.
3. Open Projects: the Now line names the card the same way, and its link opens the right project's planning page.
4. Open Jobs: the Ticket cell of a review or planner row is the card key, and it links to the card.
5. Send a message in the Planning room while another reply runs: its wait says "after F…'s reply".

### 3. Done when, as of now
- **Met:** while a review runs, Now shows the card's key linked to its page, its title and "The lead reads what F62 built, before it's yours to sign off". The top bar reads "Running: softfield · review F62". Both are live for this review.
- **Not yet:** Next in line. f62-02 built "review F68 · title · the lead reads what it built", but F339 later replaced the panel with the runner's stored plan, which prints "review: f62-claude-opus-review-on-overview-does". There's a plant for it under What next.
- **Met:** a planner reply and a checkpoint name their card the same way on Now, the top bar, Projects, the Planning room and Jobs, and a probe shows as before.
- **Your check:** on a phone, while a review or a planner reply runs.

### 5. Decisions made along the way
- **The first ticket covered Now only.** Round 1 added f62-02 and f62-03 for the other places. *The lead, f62-01, and the review.*
- **The card's plate, not a plain link,** as in the mock-up's Proposed (D3). *The review.*
- **The card's title comes from the database's card title** rather than the card file's heading. The runner keeps the two in step. *The lead, f62-01.*
- **Jobs and Projects show the key without the plate or the role line.** They are dense tables and lines, so the key alone links to the card. *The lead, f62-03.*

### 6. What next
- **Factory:** this card's Next in line work was undone by a later milestone, and nothing flagged it. Name those rows again, and catch it next time.
  > On the Overview's Next in line (factory_dashboard/templates/_partials/queue.html), name a review or planner row through job_card, as "review F62 · <the card's title>" with the key linked to its planning page, instead of "review: f62-claude-opus-review-on-overview-does".
  > A checkpoint's job and findings are recorded under the milestone of the tickets it read, not the one whose ticket triggered it: job 2611 read f62-03 but filed its findings under F275.
  > When a ticket deletes tests that another card's ticket wrote, check-tickets or the gate names that card, so its review knows its work was replaced.
  > When a ticket leaves part of its card's Done when "for a later ticket", the planner writes that later ticket in the same plan, and check-tickets warns when a card's Done when names a place no ticket lists.
- **Factory, a feature idea:**
  > On the factory floor, a review's batch crate shows its card key and title when tapped, with a link to the card, as Now's plate does.

### 8. How the work went
- About 30 lines of dashboard code took the local model 5 attempts and about 5 h (three 75-minute timeouts). It passed only after the lead's direction or on a retry. Small, spread-out UI tickets still stall it at the start.
- The checkpoint caught two real bugs the local model's own tests had missed: a planner reply named "the lead's reply" instead of its card, and the Projects link pointed at the wrong project. Its loose tests became exact checks in f62-05.
- Another milestone (F339) deleted this card's Next in line row and its tests three weeks before this review, and nothing said so. That can be a check (plant above).

### 9. What clogged the factory line
- 150 min on f62-02's two local timeouts before the lead's direction (jobs 2592, 2593), and 76 min on f62-03's first timeout (job 2601).
- The checkpoint's two fix tickets waited 24 days (21 Nov to 15 Dec) behind the board's order, holding this card's sign-off. A finished card's fix tickets should go before new work.

<!-- runner report -->
<!-- /runner report -->
