# F438: Clean-ups from reviews: home path, theme switch, adding a project

The planning thread behind F438's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 10:23

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-25 10:27

> The plan is three small tickets, one per clean-up, and nothing you see changes. All three pass the pre-flight checks.
>
> 1. **One function writes a path as ~/…**: The two functions are the same, as the note says. Neither file is the right home for the one we keep: requests already imports memory, so memory can't import it back. It moves to runner/config.py, which both already use, and the Projects page takes it from there too.
>    Action: Ticket f438-01, for the lead because runner/ is protected.
> 2. **The theme switch sets itself in one place**: The switch's own function will listen for the theme change, whether you press the switch or your device changes its theme. The copy at the top of the page goes, about 8 lines. Existing browser tests already cover the press, the device's change and the reload.
>    Action: Ticket f438-02, for the developer.
> 3. **One way into the factory for a project**: `softfield create` and a setup from the Projects page will add a project through one function. I expect few or no lines saved here, not the 6 in the note, because the new function takes some itself. It is still worth doing: a later change to how a project joins is made once. One difference stays: a setup from the Projects page asks for the first plan even when the card's thread has begun, and `create` doesn't. No test checks that through `create`, so the ticket adds one.
>    Action: Ticket f438-03, for the lead because runner/ is protected.
> 4. **F69 has a ticket on the same theme code**: F69, I want a button to switch, still has f69-13 waiting, which changes how the switch follows your device. It reads the code as it is when it starts, so the two can run in either order.
>    Action: Nothing to change.
>
> Proposals:
> - Clean-ups from reviews: home path, theme switch, adding a project (plan)
