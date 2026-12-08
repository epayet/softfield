# F354 review: Idea plate: its inline scripts move to one static idea.js

- **Status:** done, signed off by the owner on 2026-12-08.

**Status:** review round 1 done, no blocking or should-fix findings; ready for sign-off.

### 1. What changed
- Nothing you'll see: idea plates on a thread and a milestone page still do Edit first, Put them back, grey the Plant buttons on an empty box, and turn "On its way" at the press.
- The plate's five inline scripts now live in one file, `factory_dashboard/static/idea.js`, loaded once by every page. The template calls each in one short line.

### 2. How to test it yourself
1. On your phone, open the Board → F352's milestone page and scroll to "What next": two idea plates with Edit first.
2. Press Edit first on Idea 2: the box opens with the words, and "Put them back" shows.
3. Empty the box: the three Plant buttons grey out. Press Put them back: the words return and the buttons come back.
4. Only if you want it planted: press Plant. The plate turns "On its way" at once.

### 3. Done when, as of now
- **Met:** `_partials/idea.html` holds no inline script body; its five handlers are one call each to `ideaWordsChanged`, `ideaPutBack`, `ideaSendWords`, `ideaOnItsWay` and `ideaEdit` in `idea.js`.
- **Met:** the idea-plate tests in `tests/factory_dashboard/test_thread.py` pass unchanged (35 of them, browser tests among them that press Edit first, empty the box, press Put them back and Plant).

### 6. What next
- **Factory:** nothing new follows. The memory plate (f180-04) and the report page (f59-04) already plan to reuse this partial, and `idea.js` reaches them through `base.html`.

### 8. How the work went
- This was the fourth one-template "Simpler:" card on this plate. It merged after one local attempt of 7.1 minutes, with no test changed. The review only changed the file's `var` to `const` to match the other static files.

<!-- runner report -->
<!-- /runner report -->
