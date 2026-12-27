# Review: F85, real before and after pictures when you sign a card off

- **Status:** reviewed (sign-off round 2, review round 2), waiting for the owner's sign-off.

## Sign-off sheet

### In short
A card that changed a page shows real before and after pictures of it, in any project set up for pictures, and the pictures now survive slow pages, missing styles and plans that listed no page.
It matches its plan and mock-up; F85's own before can't be drawn, because the old code can't read today's database.

### This round
- **"The page couldn't be drawn … Why not just a screenshot anyway?" (5 November):** the runner no longer asks the app whether it is ready, which gave up after 5 seconds. It waits for the app to start, then gives each page up to 30 seconds. Your `--lan` dashboard played no part: the pictures use a private copy of the app. To test: F357's page has all its pictures, and the next card that changes the Overview should too. Ticket: `f85-05`.
- **"The screenshots in coaster ranker are lacking css" (11 November):** a page drawn without its stylesheet now counts as a failed picture, and the panel says which stylesheet and why. Once a project's picture setup is fixed, cards waiting for your sign-off get new pictures without a Claude job. Coaster-ranker is archived, so its own would come only once you bring it back. Tickets: `f85-06`, `f85-08`.
- **"Some older tickets got done with no screenshot" (11 November):** when a plan listed no page but the work changed one, the review now writes the list, and the pictures, before and after, are taken right after it. To test: the next such card has the panel. Cards already reviewed without a list stay without pictures. Ticket: `f85-07`.

### 1. What changed
- A card that changed a page shows "Before and after" under "What changed": a Before / After switch on a phone, side by side on a wide screen, a tap for full size, and each address opens the page as it is now.
- A picture that can't be trusted is never shown as good: the panel says why, such as a missing stylesheet or an error from the page.
- Pictures no longer depend on the plan: the review lists the changed pages itself, and a changed setup or list brings new pictures until you sign off.
- Matches the mock-up, except that each address says "opens the page as it is now" and a wide screen opens on Wide. F85's After shows "No picture was taken" inside itself, because it was being taken then.

### 2. How to test it yourself
1. On your phone, open F357's page (waiting for your sign-off). Press Before, After, Wide and Phone, then tap a picture: it opens at full size.
2. After the runner's next few picks, open F450's page. Its review corrected the first address, which had no picture: the panel now names F446's replan, with a new "taken" time and its picture. If you settled that replan first, the time is still new, but the panel says there was no "Note…" to tap.
3. At the next card that changes a page though its plan listed none, open its page after the review: the panel is there, and "What changed" says the pictures were taken after the review.
4. On a computer, open F357's page: Before and After sit side by side.

### 3. Done when, as of now
- **Met:** the runner takes the pictures itself at the review, and no job gets a browser.
- **Met:** each project says how its app is served for pictures. Softfield, travel-companion and epayet.github.io have it set up; Coucou, archived, doesn't yet.
- **Met:** the card's page shows the pictures right under "What changed", phone and wide, Before / After, with full size on a tap.
- **Met:** the review says in one line whether the after matches the mock-up, or that the pictures came after it when it wrote the list itself.
- **Met:** the planner lists the pages whenever it draws a mock-up, and the setup session sets up the pictures for a new project with pages.
- **Your check:** Before / After reads well on your phone on a real card, F357 for instance.
- **Your check:** a card waiting for sign-off gets new pictures by itself when its list or its project's setup changed, F450 first.
- **Your check:** a card whose plan listed no page gets its pictures after its review. No card has needed it yet, so only the tests show it.

### 5. Decisions made along the way
- **No pictures are taken again while you pause the factory or a project, or for an archived one.** The folder is yours then, and the after would have shown your unfinished changes. *The review.*
- **The before is always from the card's own start, in a later sign-off round too.** It had moved to the round's start while the page still said "at the card's start". The other option was a before per round, which hides most of the card's change. *The review.*
- **One card's pictures per pick.** Several cards waiting get theirs one after the other, so no job waits long. *The lead, on f85-08.*
- **The unstyled picture's file is kept, but the page shows only the reason.** It helps whoever fixes the setup. *The lead, on f85-06.*

### 6. What next
- **Factory:**
  - F85's before answers an error because the old code can't read today's database; F260 fixes that for new cards, and its two tickets are ready on the board.
  - A picture that failed by itself is not tried again until the setup or the list changes:
    > On a card's Before and after panel, give me a "Take them again" button when a picture failed, so the runner takes that card's pictures at its next pick without a new review.
  - A card with no panel doesn't say why:
    > On a card waiting for my sign-off with no before and after pictures, say why in one line: it changed no page, its review came before pictures were listed, or its project isn't set up for them.
  - Code this card touched:
    > Simpler: in `runner/shots.py`, `take` is always given the card's own start tag now; let it work the tag out from the card's key and drop the argument from its callers in `runner/milestone.py` and `runner/loop.py`, about 5 lines less.

### 7. Left for later
- `bug-58`, set aside on the board: a card's page shows some Markdown marks as written.
- Pictures in the light theme, and pictures for planner jobs, stay in the card's "Later".
- An app that redirects to another port of this machine could get one read-only request past the browser's rule. No project does this; if one ever does, the fix is to refuse redirects in `runner/shots.py`.

### 8. How the work went
- All four tickets of this round merged at the first attempt. Both faults the review found were in how the new code meets older rules, the pause and the sign-off rounds, which the tickets didn't name.
- The wrong before was found in this card's own list of pictures, not in a test: every test reviewed a card in its first sign-off round. One now covers a later round.

<!-- runner report -->
<!-- /runner report -->
