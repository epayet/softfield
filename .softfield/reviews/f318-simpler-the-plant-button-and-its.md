# Review: F318, one Jinja macro for the Projects page's plant-and-ask button and its words

- **Status:** done, signed off by the owner on 2026-12-05.

**Status:** review round 1 done, no stop · score 8/10

### 1. What changed
- Nothing you can see: the Projects page's "Plant and ask the lead" buttons and their "On its way…" words now come from one small macro file, `_partials/plant_ask.html`.
- The sentence is written once, so a change of wording lands on Needs you, the app row and the stack row together; a test keeps it to one template.
- The two "No stack yet" rows in `projects.html` are one; the four copies of the button and two of the words are gone.

### 2. How to test it yourself
1. Open Projects on your phone: coucou's plate shows "No stack yet: the factory can't run it." and "Plant and ask the lead for a stack".
2. Press it: "On its way: the runner plants it and asks the lead at its next pick" takes its place; reload, and the same words stay.
3. When an app is broken, Needs you and its plate both show "Plant and ask the lead to fix it", and pressing one shows the same words.

### 3. Done when, as of now
- **Met:** one macro file draws the button, its sent box and the on-its-way words; `projects.html` and `app_row.html` use it (and `asked_order.html` for a request already sent).
- **Met:** the on-its-way sentence is in one template only, checked by a test.
- **Met:** the two "No stack yet" rows in `projects.html` are one.
- **Your check:** the page looks and works as before; all 4,447 tests pass and the live page reads as it did, but pressing the button on a device is yours.

### 5. Decisions made along the way
- **The new test the ticket asked for was replaced by one on the pressed button's words.** The developer's test repeated two existing ones; nothing checked that the button, now in a macro, still writes the sentence when pressed. *The review.*

### 6. What next
- **Factory:**
  > When the lead writes a ticket that only moves code around, ask for a test that fails before the change (like "the sentence is in one template"), not one for behaviour that already works, so tests-fail-on-main doesn't cost the first attempt.

### 8. How the work went
- The ticket asked for a new test of unchanged behaviour; the developer's first try passed on main and failed the tests-fail-on-main gate. The second try added the one-template check, which can fail. The lesson is the Factory line in 6.

### 9. What clogged the factory line
- 36 minutes on f318-01's first attempt, lost to tests-fail-on-main for a test the ticket made impossible to fail; fix: the Factory line in 6.

<!-- runner report -->
<!-- /runner report -->
