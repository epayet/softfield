# F376 review: Tell the planner and lead tickets who has the web and who doesn't

- **Status:** done, signed off by the owner on 2026-12-10.

**Status:** review round 1 done. The review found one nit and left it as written. Ready for sign-off.

### 1. What changed
- The planner now knows its tickets run without the web. When a ticket needs something from a page (a version, an API's shape, a price), the planner puts that fact and its link in the ticket's Context while planning.
- A lead ticket is now told up front that it has no web. When the ticket is missing a fact from a page, the job changes nothing and names the fact in its final message. It doesn't guess. No job gains or loses a tool.

### 2. How to test it yourself
1. On your phone, open Planning and ask a planner something that needs a current fact, such as "plan using the latest version of X".
2. Read the tickets it writes: the version and its link should be in each ticket's Context, not left for the job to look up.
3. Later, when a lead ticket stops on a missing fact, its final message on the run page names that fact. It doesn't build on a guess.

### 3. Done when, as of now
- **Met:** the planner's prompt, on a card's thread and on the general one, says once that the tickets it writes have no web and must carry what they need from a page. A test covers both threads.
- **Met:** a lead ticket's prompt says it has no web and must stop rather than guess. A test checks the wording.
- **Met:** no job's tool list changes. The diff touches only the two prompt texts and their tests.

### 8. How the work went
- A one-ticket change to two prompt lines merged on the first attempt with no escalation. The card spelled out both sentences in D1 and D2, so the lead had nothing to decide. The bracketed list in the planner's new line leaves out escalations, but "nothing else" already covers them.

<!-- runner report -->
<!-- /runner report -->
