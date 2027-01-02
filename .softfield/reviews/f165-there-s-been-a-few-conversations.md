# Review: F165, A point that speaks of a mock-up opens it in one tap

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
Old mock-ups open with their picture again, and a mock-up no longer drops out of a card's list when a later reply forgets it.
It matches its plan and its mock-up, from the pages' text and code: no picture was taken before this review.

### 1. What changed
- The mock-up pages of F8, F17, F65, F67, F68 and F94 show their picture again. They were stored under a folder that has since moved.
- F54's mock-up was never kept, so its page now says "The mock-up's file isn't in the repo any more" and gives the file's name.
- When a reply lists its proposals and forgets a mock-up still on the card's plan, the runner puts it back in "This card's steps", with the lead's own title and key points.
- The pictures of the two pages below were taken after the review.

### 2. How to test it yourself
1. Open F67's mock-up page (`/planning/f67/proposals/f67-mockup`): the picture shows. On a phone, press "Open the mock-up".
2. Open F54's (`/planning/f54/proposals/f54-mockup`): a dashed box says the file is gone.
3. On a card that waits for your approval with a plan and a mock-up, send a comment about the plan only. After the reply, "This card's steps" still has the mock-up, and it opens with its picture and its key points.

### 3. Done when, as of now
- **Met:** F67's mock-up page offers its picture, and F54's says its file is gone (both read on the live dashboard).
- **Met:** a reply that lists only the plan leaves the card's mock-up in its list (the tests).
- **Met:** a mock-up the lead draws without listing it, or one followed by a reply with no proposals, stays in the list: the two older tickets this relied on merged in October. This holds for new replies; lists stored before today are as they were, so F68's still shows only its plan.
- **Your check:** on a real card, the mock-up is still listed after a reply about the plan only. No reply has been written since this merged.

### 5. Decisions made along the way
- **A mock-up put back keeps the lead's own title and key points.** The ticket gave it a new entry saying "The lead drew this mock-up without listing it", which was wrong for one already listed and dropped its key points. *The review.*
- **A mock-up this reply redrew without naming it still gets the runner's short entry.** Its older key points could describe the picture before the change. The other option is to show them anyway. *The review.*

### 6. What next
- **Factory:**
  - Builds on this card:
    > When a reply changes a mock-up I have already seen, say "changed since you last saw it" on its step in the card's list, so I know to open it again.
  - Older complexity in the files this card touched:
    > Simpler: `with_mockups` in `runner/planner.py` and `_with_adr_00` in `runner/planner_job.py` each write out the same "Listed by the runner" proposal; make it one small function both call, about 8 lines less.
    > Simpler: `proposal_review` in `factory_dashboard/proposal.py` sorts the key points twice and throws the first result away, and the helpers that read a mock-up's path sit in `factory_dashboard/planning.py` though only this page uses them; drop the first sort and move the helpers, about 3 lines less.

### 8. How the work went
- All three tickets passed at the first attempt: two by local Qwen in October, one by Sonnet today. The checkpoint rightly asked for the test of an old mock-up that Qwen had left out.
- The gap was in the last ticket, which asked for the same wording for a mock-up that was forgotten and one that was never listed.

<!-- runner report -->
<!-- /runner report -->
