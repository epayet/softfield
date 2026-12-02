# F326: Idea plate: test "still plantable" once, not twice

- **Status:** done, signed off by the owner on 2026-12-02.

> **Status:** review round 1 done, no findings; ready for sign-off.

### 1. What changed
- Nothing you'll see: idea plates look and behave exactly as before (plantable, on its way, planted, refused).
- The plate's template decides "can still be planted" on one line, and its branches read that answer; the template is 4 lines shorter.

### 2. How to test it yourself
1. On your phone, open Planning → F302's thread: both ideas show "Planted · open its thread" linking to F326 and F327, with no buttons.
2. Open a review with an idea not yet planted: it still shows Plant and ask the lead, Plant and Edit first.

### 3. Done when, as of now
- **Met:** one condition, read in both places (D1): `plantable` is set once and the `if/elif/else` uses it; "your words" stays in the tag line.
- **Met:** nothing on screen changes (D2): the F164, F302 and F327 plate tests pass, and the live F302 thread draws both planted plates as before.

### 5. Decisions made along the way
- **Two existing tests now check the planted link's words.** The checkpoint found the planted-state test only checked the link's address, not what the plate says; D2 had planned no test change. *Developer, f326-02-fix-one-plantable-condition-tests.*

### 6. What next
- **Factory:**
  > Simpler: factory_dashboard/templates/_partials/idea.html draws the lead's line under "your words" the same way in its on-its-way and planted branches; move that `{% if idea.sent %}` block above the branch for both, saving about 3 lines.

### 8. How the work went
- A one-template refactor went through the local model in one attempt each, with the checkpoint adding the only test it lacked; small "Simpler:" cards like this one are a good fit for the developer.

<!-- runner report -->
<!-- /runner report -->
