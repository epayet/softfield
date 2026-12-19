# Review: F293, The planner stops telling the owner what they already know

- **Status:** done, signed off by the owner on 2026-12-19.

**Status:** review done after round 1: ready for your sign-off. The review fixed its two findings itself.

### 1. What changed
- The planner no longer spends a point telling you to accept an ADR before approving its plan, that a ticket relies on ADR N, or that the plan waits for Approve: the dashboard already says these. A real choice an ADR carries ("turn it down and the plan loses f292-02") is still a point.
- A card with nothing on screen no longer gets a "No mock-up" point.
- A bare "go" still gets its one short point saying the plan waits for your Approve, since you wrote it thinking it started the work.

### 2. How to test it yourself
1. On a card whose plan carries a Proposed ADR, write a note on its thread and read the reply: no point should tell you to accept the ADR first.
2. On a card with no page changes, check the reply has no "No mock-up" point.
3. On a thread with a plan waiting, write just "go": one point saying it waits for Approve, nothing else.

### 3. Done when, as of now
- **Met:** the planner's brief, on card threads and the general thread alike, asks for no point about the ADR-then-plan order, a ticket relying on an ADR, or a plan waiting for Approve, and says the dashboard tells you itself (tested).
- **Met:** the mock-up rule says work with nothing on screen gets no point about a mock-up (tested).
- **Met:** the rule is written once for terminal sessions too, in the lead's shared instructions rather than your preferences file (see 5).
- **Met:** the tests pass, and the full runner and dashboard suite is green after the review's fixes.
- **Your check:** the next few planner replies on the dashboard read without these points.

### 5. Decisions made along the way
- **The rule went into the lead's shared instructions, not your preferences file.** D3 put it in the package's default `owner.md`, but your machine has its own `owner.md` that replaces it, so no job ever read it there. ADR 59 also says your preferences never go into the package. Since any owner would want it, it's craft and ships in `lead.md`'s Planning room. The other option was a Remember line for your own file, which would leave other owners without it. *The review.*
- **A bare "go" keeps its one point.** The new rule contradicted the older one for this reply. The review kept the older one as the exception, because that point tells you something you didn't know. *The review.*

### 6. What next
- **Factory:**
  - > The ticket check should refuse a ticket that edits runner/instructions/author/owner.md or engineering.md, since ADR 59 says a preference never goes into the package and this machine's own files hide those defaults anyway.
  - > On a card's thread, show how many of the lead's points in each reply had nothing for me to do, so I can see whether the planner still tells me things I already know.

### 8. How the work went
- The card was planned on 24 Nov, a week before ADR 59 changed where preferences live, and nobody checked the plan against it before the run. As a result one of its three decisions went into a file this machine never reads. The ticket check suggested in 6 would catch this.
- A new rule added beside an older one contradicted it, and only a read of the whole list caught it. Prompt tests check that wording is present, not that it agrees with the rest.

<!-- runner report -->
<!-- /runner report -->
