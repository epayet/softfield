# F361 review: No stack plant on the Projects page while the lead is setting a project up

- **Status:** done, signed off by the owner on 2026-12-08.

**Status:** review round 1 done. The review found 1 should-fix and 1 nit and fixed both itself; ready for sign-off.

### 1. What changed
- On Projects, a project the lead is still setting up no longer shows "No stack yet" or "Plant and ask the lead for a stack": its setup makes the stack itself.
- Once setup ends without a stack, the row and its button come back on their own, as before.

### 2. How to test it yourself
1. On your phone, start a new project from the Projects page (an idea without the Docker box ticked).
2. While its plate says the lead is setting it up, check it shows no App row and no "Plant and ask the lead for a stack".
3. When the setup job ends and the project has no stack, check "No stack yet: the factory can't run it." and the plant button are back on its plate.

### 3. Done when, as of now
- **Met:** while a project is setting up, its plate has no stack row, no plant button and no "on its way" stack row (tested; no project is setting up on the live database to show it).
- **Met:** the row returns by itself once setup ends without `[run]`.
- **Your check:** steps 1 to 3 on a real new project.

### 6. What next
- **Factory:**
  > Once a project's setup finishes without a stack, say on its plate whether the lead chose no stack on purpose, so "No stack yet" isn't the first thing I see on a project that doesn't need one.

### 8. How the work went
- The local model got the code right in one attempt, but one of its three tests built a plant request with no text, so it passed with or without the fix. The review gave it the real request's shape and a check that fails without the change.

<!-- runner report -->
<!-- /runner report -->
