# Milestone F364: Plant buttons stay switched off until the box has words

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f364-the-buttons-to-plant-stuff-should-start`. Report: [`.softfield/reviews/f364-the-buttons-to-plant-stuff-should.md`](../reviews/f364-the-buttons-to-plant-stuff-should.md).
> Planted by the owner on 2026-12-07.

## Notes
The buttons to plant stuff should be greyed out or something until I start typing something

## Why
The Planning room's Plant box (`factory_dashboard/templates/planning.html`, `#plant`) shows its three buttons, Plant and ask the lead, Plant and build and Plant, fully lit on an empty box. Pressing one does nothing but bring up the browser's "Please fill out this field" (the box is `required`). A review's idea plate (F302) already greys its buttons on an emptied box, but only Plant and ask the lead and Plant change look: `.btn.build` has no switched-off style, so Plant and build stays lit there.

## Outcome
The Plant box's three buttons are switched off (dashed, grey) until the box holds a letter, and switch off again when it is emptied or after a plant. Every `.btn` has one switched-off look, so the idea plate's Plant and build greys out too.

## Done when
- on `/planning`, with the box empty or holding only spaces, the three Plant buttons are disabled and drawn dashed and grey
- typing a letter enables all three; emptying the box disables them again
- Try again on a refused note fills the box and the buttons are enabled
- after a plant the redrawn box is empty and its buttons disabled
- a disabled Plant and build shows its stripe in the rules' ink, not the hazard yellow, on the Plant box and on an idea plate

## Decisions
- **D1. The Plant box only, plus the shared look.** The change is the `#plant` form in `planning.html` and the button CSS. The waiting plant's Save, a thread's Send and Start a project are left as they are: they aren't "plant" buttons, and their boxes start filled or are guarded by `required`.
- **D2. Disabled in the HTML, switched by the page's one input listener.** The three buttons render `disabled` (the box is always empty when the form is drawn, F13 redraws it after each plant). The `document` `input` listener already in `planning.html`'s script (it clears `again` on an emptied box) also sets each button's `disabled` from `!text.value.trim()`. Try again's `onclick` dispatches an `input` event on the box after filling it. On load the same check runs once, so a box the browser restored keeps its buttons on.
- **D3. One switched-off look for every `.btn`.** `.btn:disabled` (muted words, transparent, 1px dashed muted edge, default cursor) replaces `.btn.go:disabled` and the plate-only `.idea .btn.plain:disabled`; `.btn.build:disabled::before` uses `--stripe-dim`. No new token; ornament stays in ink and rules.
- **Builds on** F302's switched-off plate and the f81-03 buttons; **makes removable** `.btn.go:disabled` and `.idea .btn.plain:disabled` in `dashboard.css`, removed in f364-01.

## Before and after
- `/planning`

## Mock-up
`.softfield/cards/f364-mockup/plant-box.html`

## Tickets
- `f364-01-plant-buttons-wait-for-words` (developer)
