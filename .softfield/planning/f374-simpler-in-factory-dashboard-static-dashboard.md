# F374: Drop three unused button rules from the dashboard stylesheet

The planning thread behind F374's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-08 18:01

> Simpler: in factory_dashboard/static/dashboard.css, drop `.idea .btn.solid` and `.idea .btn.line`, which no template uses any more, and `.btn.first:disabled`, which `.btn:disabled` now covers (about 3 lines). From F364's review.

## The lead, 2026-12-08 18:07

> I checked the stylesheet against the templates and scripts, and you're right about all three rules. I've drafted one small ticket for a developer to remove them. There's no mock-up because nothing on screen changes.
>
> 1. **All three rules can go**: No template, script or Python file puts `solid` or `line` on a button, so `.idea .btn.solid` and `.idea .btn.line` style nothing. `.btn:disabled` (from F364, The buttons to plant stuff should wait for words) comes later in the file, carries the same weight as `.btn.first` and sets the same four things, so a switched-off Approve first… keeps its dashed look without its own rule.
>    Action: One developer ticket, f374-01-drop-dead-button-rules, about 3 lines of CSS.
> 2. **One line next to them stays**: `.btn.first:disabled i` hides the yellow stripe on a switched-off Approve first…. `.btn:disabled` doesn't do that, so removing it would leave a stripe on a dead button. The ticket keeps it.
>    Action: Written into the ticket and into D2 on the card.
> 3. **A test that keeps the look**: Removing a rule can quietly change how a button looks. The test opens a proposal page where both Approve buttons are switched off. It checks that Approve first… has the same colour, background and dashed edge as Approve plan, with no stripe. It also checks that the three rules are gone, so it fails before the change, as the checks require.
>    Action: Part of the ticket.
> 4. **No mock-up**: Nothing on any page looks different afterwards, so there are no before and after pictures to draw.
>    Action: Nothing.
>
> Proposals:
> - F374, Drop three unused button rules from the dashboard stylesheet (plan)
