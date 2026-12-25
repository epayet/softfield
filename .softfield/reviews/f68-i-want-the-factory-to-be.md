# Review: F68, the dashboard is called SoftField

- **Status:** done, signed off by the owner on 2026-12-25.

**Status:** the logo ticket added after your message of 28 October is reviewed (round 1), ready for sign-off.

### In short
The top bar and the browser tab now show the logo you chose, a sprout with two full leaves in a crate, and the name as one word.
The logo matches mock-up A shape for shape, after one fix to the name by this review.

### 1. What changed
- **New: the logo as you chose it.** Two filled leaves and a crate with two flat planks replace the thin curls and upright slats the local model drew. The browser tab's icon is the same drawing.
- **New: "SoftField" is one word.** A small gap made it read "Soft Field" on the laptop and the phone.
- **From the first review:** the dashboard is called SoftField, in yellow and green, on every page and in every tab title. Clicking the logo or the name opens the Overview for the project you had chosen.

### 2. How to test it yourself
1. On the laptop, open the Planning page: top left, the sprout has two full green leaves, the crate has flat planks, and "SoftField" has no gap in it.
2. Press the theme switch: the logo and the name change colour and stay readable.
3. Look at the browser tab: the same logo as its icon. If it still shows the old one, reload the page; browsers keep icons for a while.
4. Click the logo: the Overview opens, with the same project chosen.
5. On the phone, open the Board: the logo and the whole name fit on the top row, and a tap on them opens the Overview.

### 3. Done when, as of now
The card has no Done when of its own; these are its outcomes and the logo ticket's.
- **Met:** the logo and the tab icon are the mock-up's drawing, with no upright slats (tests on both files).
- **Met:** the leaves and the crate take the theme's green and yellow, dark and light (browser tests).
- **Met:** the name, the page titles and the link back to the Overview (tests, and pictures of the top bar on both widths and themes).
- **Your check:** the logo at its real size on your laptop, your phone and the browser tab.

### 5. Decisions made along the way
- **The logo sits 3 px further left on a wide screen, 4 px on a phone.** The new drawing has more empty space at its side, so this keeps the crate in line with the stripe and the tabs. *The lead on f68-09.*
- **The logo stays a little smaller than in the mock-up,** 28 px against 30, and 24 against 26 on a phone, so the phone's top row still fits. *The lead, in the ticket f68-09.*

### 6. What next
- **Factory:**
  > When a card has a mock-up but no after pictures were taken, the review's instructions say "none" and never name the mock-up; name it anyway (review_pictures in runner/milestone.py), so the review still compares the page with it.
  > Simpler: in tests/factory_dashboard/test_app.py, remove test_the_logo_themes_differ, since test_the_logo_follows_the_theme_tokens already checks each colour in both themes; it saves about 28 lines.
  > The browser tab's icon shows a small mark when something needs me, so I can tell from another tab without opening the dashboard.

### 7. Left for later
- Home-screen icons for a phone: only if you add the dashboard to your home screen.

### 8. How the work went
- The first review said the logo matched the mock-up without comparing the two drawings; you were the one who noticed. A test now holds the logo to the mock-up's exact shapes.
- The gap in the name was there from the first build, and only pictures of the page showed it. A browser test now checks that the two halves touch.

### 9. What clogged the factory line
- **The logo fix waited about 8 weeks,** from 28 October to 25 December, for 3 minutes of work: it kept its card's place on the board. When something small bothers you, move its card up.

<!-- runner report -->
<!-- /runner report -->
