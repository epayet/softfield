# Review: F25, The lead checks a planted idea is still needed before it answers

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
Before it answers on a planted idea, the lead is now told to check whether the idea is already done, overtaken by later work, or still open.
It follows its plan (there was no mock-up); no reply has been written under the new rule yet.

### 1. What changed
- The lead reads the code the idea is about and the recent commits. If the idea is done or no longer makes sense, its first point says so, names the commit or card, and suggests dropping it.
- An idea that a card being built already covers is merged into that card. The lead now looks for repeats among all cards, the ones being built and the done ones too.
- The check runs in every reply until you approve the plan, and on the general conversation when your message brings an idea. It doesn't run on a card that is already approved or built.

### 2. How to test it yourself
1. Plant something you know is done, for example "show In short above the lead's points", with "Plant and ask the lead". The reply's first point says it is already done, names F207 or its commit, and suggests dropping it, with no plan to approve.
2. Open "Remove seed" at the bottom of that conversation and press Remove: the idea leaves the board.

### 3. Done when, as of now
- **Met:** the lead's instructions ask for the check against the code and `git log`, on a card's conversation and on the general one (the tests).
- **Met:** the search for repeats covers the cards being built and the done ones (the tests).
- **Your check:** a real reply on an idea that is already done opens by saying so, names the commit or card, and suggests dropping it.

### 5. Decisions made along the way
- **The check stops once a plan is approved.** As built, it ran on every message, so your feedback on a finished card could have been answered with "already done, drop it". *The review.*
- **An idea that is done gets no draft plan.** After "Plant and build" the runner approves a drafted plan on its own, so finished work could have been built again. *The review.*
- **An idea that is still open gets no point saying so.** The plan's expected outcome has the reply say it, but a later rule of yours leaves out checks that found nothing. The other option is one line on every first reply. *The review.*

### 6. What next
- **Factory:**
  - Builds on this card:
    > When the lead's reply says a planted idea is already done, put the Remove button on that point, so I don't have to scroll to "Remove seed" at the bottom of the conversation.
  - Older complexity in a file this card touched:
    > Simpler: in `tests/runner/test_prompts.py`, about ten tests each spell out the same pair of planner prompts and the same `format` call with dummy values; share one list of the two prompts and one small helper that fills them in, about 20 lines less.

### 8. How the work went
- Sonnet did the one ticket at the first attempt. It built the ticket as written; the gap was in the ticket, which said "before answering" and left out the plan's "before approval".

<!-- runner report -->
<!-- /runner report -->
