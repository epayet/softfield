# Review: F283, light up matching cards on the board as you type

- **Status:** done, signed off by the owner on 2026-12-26.

> **Status:** sign-off round 2, reviewed, ready for your sign-off.

### In short
Typing in the board's Find box lights up the matching cards in place, and Next › now follows you down the page.
It matches the plan and the mock-ups, with one small change: the floating plate comes a little earlier than planned.

### This round
- **"The next button stays on top and I can't click next when I start scrolling":** once the Find box is out of sight, a small plate floats at the bottom left with ‹, what you typed, "2 of 4 lit", Next › and ×. It leaves when you scroll back up to the box.
- **How to test it:** step 2 below.
- **Tickets:** f283-03 built it; f283-04 and f283-05 made its tests check what they claim. The review then fixed four faults in the plate: the first press of ‹ skipped the last lit card, the count was cut short on a phone, the plate came too late there, and its buttons looked pressable with nothing lit.

### 1. What changed
- The board's box is now **Find**: typing lights up the cards whose number or title holds every word you typed. The others fade in their places, with no reload, so you can still drag a lit card past them.
- `38` or `f38` lights F38 alone, never F380. "N lit", **Next ›** and a tag on each plot say where the lit cards are; on a phone Next › opens the right stage.
- **New:** the floating plate keeps ‹, Next › and × in reach while you scroll. It sits beside the Top button and above the Send new order bar.
- The pictures show the board with an empty box, so neither the light nor the plate is in them. The browser tests and a picture taken during the review show the plate matches the mock-up, except that "Find" and your words are on two lines.

### 2. How to test it yourself
1. On the phone, open the board and type `top bar` in Find: the matching cards light up with the words marked, the rest fade, and the plots say "N lit".
2. Scroll down until the box is gone: the plate appears at the bottom left. Press Next › and ‹: each brings a lit card to the middle, and the count follows.
3. Press × on the plate: the light, the plots' tags and the plate all go.
4. Type `38`: only F38 lights up. Drag a card, scroll down, and check that the plate sits above the Send new order bar. Press Cancel.
5. Type `shelf` and press Show only these: the page reloads with only the matching cards.

### 3. Done when, as of now
- **Met:** D1, one box two ways: typing and Enter light cards up without a request; Show only these sends the old form.
- **Met:** D2, what lights up: the number and title only, every word in any order, card numbers matched whole.
- **Met:** D3, how it looks: the fading, the lit edge, glow, tag and marks, "N lit", Next › and the plots' tags.
- **Met:** D4, it stays on through a drag, a refresh and the developer's view; a reload starts dark.
- **Met:** D5, Next › stays in reach: the plate, both ways round, sharing its place with the box's Next ›.
- **Your check:** how the light and the plate look on your phone, in both themes.

### 5. Decisions made along the way
- **The plate comes when the box itself is out of sight, or behind the top bar.** The plan waited for the whole row of buttons to go, which on a phone left a stretch of scrolling with no Next › at all. *The review.*
- **‹ and Next › on the plate turn grey when nothing is lit.** The box's own Next › already did. *The review.*
- **A faded card also comes back when it holds the focus, not only under the pointer.** That way someone using the keyboard, or Next ›, sees what they are on. *Developer, f283-01.*
- **A lit card takes a faint wash, and a bug's stripe stays.** The mock-up drew it and the build had left it out. *The review, round 1.*

### 6. What next
- **Factory:**
  > Let a card's before and after pictures type words in a box and scroll down first, as they can already make a tap, so a picture shows things like the board's lit cards and the Find plate.

  > When a card I'm waiting to sign off has only a small tests-only fix left, run that fix before other cards' lead tickets, so the card's review doesn't wait for weeks.

  > On the board, let Next › also mark the lit card it went to, so I can tell which one I'm on after scrolling around.

### 8. How the work went
- Two checkpoints looked hard at the tests, rightly, but neither saw the four faults in the plate itself. Three of them show up as soon as it is tried on a phone, on the first press of ‹, or with nothing lit.
- The mock-up had the same ‹ fault, and the build copied it: a working mock-up's script is a picture to follow, not code to trust.

### 9. What clogged the factory line
- The last ticket, f283-05, changes only tests and took 3 minutes, but waited from 8 to 26 December. The second suggestion in item 6 is the fix.
- f283-03 lost 68 minutes to two failed local attempts before Sonnet built it in 7.

<!-- runner report -->
<!-- /runner report -->
