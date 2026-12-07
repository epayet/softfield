# F354: Idea plate: its inline scripts move to one static idea.js

The planning thread behind F354's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 14:36

> Simpler: factory_dashboard/templates/_partials/idea.html carries three long inline scripts (the Plant buttons' config-request, Edit first and Put them back); move them into one small static idea.js with named functions, so the template drops about 6 dense lines and the behaviour gets one place to read. From F341's review.

## The lead, 2026-12-07 20:24

> I've planned F354 as one developer ticket. It moves all of the idea plate's inline code into a new `factory_dashboard/static/idea.js` and changes nothing on screen.
>
> 1. **Five handlers move, not three**: Your note names three inline scripts: the Plant buttons' config-request, Edit first and Put them back. The plate has two more. The text box greys out the Plant buttons when it's empty, and the Plant buttons turn the plate "on its way" when pressed. If those two stayed in the template, half the behaviour would still live there, so all five move to idea.js.
>    Action: Card Decision D1; ticket f354-01.
> 2. **Named functions, each called from one short attribute**: idea.js gets five plain functions, such as ideaEdit and ideaSendWords. The template keeps one call per button (onclick="ideaEdit(this)"), so it still shows which button does what. Plates that the page swaps in later need no extra setup. The other option is one listener for the whole page, but that would hide which elements have behaviour, so I'm not using it.
>    Action: Card Decision D2.
> 3. **Loaded once, by the base page**: The plate appears on a card's thread and its milestone page, and two ready tickets will use it too: f59-04 (F59, Periodic review of the factory: ideas on the reports page) and f180-04 (F180, How does one mould their taste: the memory plate). So idea.js loads from base.html, next to charts.js and notify.js, and no page has to remember to add it. The file is a few hundred bytes.
>    Action: Card Decision D3.
> 4. **No mock-up, no new test**: Nothing on screen changes, so there's no mock-up and no pages to photograph. The plate tests that already exist in test_thread.py cover Edit first, sending changed words, an emptied box, Put them back and words you sent earlier. They must pass without changes.
>    Action: Card Decision D4.
> 5. **The memory plate may copy the old inline code first**: f180-04 (F180, How does one mould their taste) copies this plate's shape, and it is ahead of this card in the queue. It will probably copy the inline code as it is today. Moving that code too is a one-line follow-up, best done when F180's review suggests its own "Simpler:" card, not by holding F180 back.
>    Action: Nothing now; F180's review picks it up.
>
> Proposals:
> - F354: the idea plate's scripts move to idea.js (plan)
