# Review: F414, A starred reply goes before every project's other replies

- **Status:** reviewed in round 1, waiting for the owner's sign-off.

## Sign-off sheet

### 1. What changed
- You were right: a starred reply went first in its own project only, so travel-companion's replies all went before Softfield's starred one. Now it goes before every project's other replies.
- This covers an idea planted with Fast lane on, and a star you set by hand. Only the job already running and the fast lane's own work go before it.
- The Queue page lists it in that place, and its Why here reads "starred: goes before your other replies; only the fast lane goes first".

### 2. How to test it yourself
1. While a job runs, plant an idea in travel-companion with Ask the lead, then one in Softfield with Ask the lead and Fast lane on.
2. After the runner's next pick, open Queue: Softfield's starred reply is above travel-companion's.
3. Tap the starred row: Why here says it is starred.
4. When the starred reply is written, check in History that it ran before travel-companion's.

### 3. Done when, as of now
- **Met:** with replies waiting in both projects, a starred one in Softfield goes before travel-companion's unstarred ones (tests that run the real round with two projects).
- **Met:** the Queue page's list puts it in that place, and its Why here says it is starred (tests on the stored list).
- **Your check:** both on the real queue. No reply was waiting during the review, so the live page couldn't show the case.

### 5. Decisions made along the way
- **A starred reply also goes before the other projects' escalations, last attempts, checkpoints and reviews, unless they are in the fast lane.** The plan spoke of replies only, but its new step comes before all queued jobs; inside one project replies already went before those. *The lead, on f414-01.*

### 6. What next
- **Factory:** the runner and the Queue page now agree on the order; the desk still counts one project at a time.
  > On the desk, a waiting reply's place ("next, after…", "2nd in line") counts only its own project's replies (`reply_line` in `factory_dashboard/coming.py`): count the replies of every project that go before it, in the Queue page's order.
  > Simpler: in `runner/loop.py`, `work_queue` takes three switches for which part of the line to run (`take_tickets`, `lane_only`, `starred_only`); make them one argument that names the part, about 10 lines less.
  > Let me star or unstar a waiting reply from its row on the Queue page, so I can put it first without opening its thread.

### 8. How the work went
- Sonnet finished the one ticket at its first attempt, in 6 minutes for $0.74. The ticket listed each case to test through the real round, which F381's review had asked for, and this review found no fault in the behaviour.
- The review removed a second switch in the runner that did what an existing one already did.

<!-- runner report -->
<!-- /runner report -->
