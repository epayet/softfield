# F364: Plant buttons stay switched off until the box has words

The planning thread behind F364's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-07 23:28

> The buttons to plant stuff should be greyed out or something until I start typing something

## The lead, 2026-12-08 01:36

> I drew the mock-up and wrote one developer ticket. The Plant box's three buttons will stay greyed out until you type something, and Plant and build on an idea plate will grey out too.
>
> 1. **Which buttons: the Planning room's Plant box**: On /planning, Plant and ask the lead, Plant and build and Plant look ready even when the box is empty. Pressing one only brings up the browser's "Please fill out this field". From now on they're greyed out (dashed edge, grey words) until the box has a letter in it; spaces alone don't count. They go grey again when you empty the box, and after each plant. Try again on a refused note puts its words back in the box, so the buttons come on.
>    Action: Ticket f364-01, built from the mock-up.
> 2. **A gap on the idea plates gets fixed too**: A review's idea plate (F302, Edit a review's idea in its own plate before planting it) already greys its buttons when you empty its box. But Plant and build has no greyed-out look, so it stays lit and yellow-striped. Every button now shares one greyed-out look, and Plant and build's stripe turns grey. This replaces two separate rules that only covered some buttons; the same ticket removes them.
>    Action: Part of f364-01.
> 3. **Left as they are: Save, Send and Start it**: The Save on a waiting plant, a thread's Send and Start a project don't plant anything. Their boxes either start out filled or already refuse to send when empty. Greying them out too would be a separate change. Plant one if you want it.
>    Action: Nothing.
> 4. **Mock-up and what the review photographs**: Today and Proposed of the Plant box on /planning, both with the box empty. You can type in the Proposed one to see the buttons come on. The review takes a picture of /planning.
>    Action: Mock-up .softfield/cards/f364-mockup/plant-box.html.
>
> Proposals:
> - The Plant box with its buttons greyed out until you type (mockup)
> - F364: Plant buttons wait for your words (plan)
