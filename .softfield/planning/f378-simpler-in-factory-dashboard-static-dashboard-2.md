# F378: Idea plate buttons: drop the rule that repeats .btn and keep their edges

The planning thread behind F378's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-09 09:04

> Simpler: in factory_dashboard/static/dashboard.css, cut `.idea .btn` down to `padding: 0 14px`, since `.btn` already sets its font, spacing, capitals, border, height and cursor, and update the F364 comment above `.btn:disabled` that mentions its `border: 0` (about 2 lines). From F374's review.

## The lead, 2026-12-09 09:31

> I wrote one developer ticket and a mock-up. Cutting `.idea .btn` changes how the idea plate looks, so that is the first point.
>
> 1. **The cut changes how the plate looks**: Most of `.idea .btn` does repeat `.btn`, but `border: 0` does more than that. It comes after `.btn.plain` and `.btn.build` in the file and weighs the same, so it wipes their edges. On a review's idea plate today, Plant and Edit first show as bare words, and Plant and build has its stripe but no yellow edge. Once the cut is made they get the same edges as the Plant box's buttons on /planning. I'm doing it anyway: a borderless 'Plant' reads as text rather than a button, and F364 (Plant buttons stay switched off until the box has words) meant to give every button one look.
>    Action: Card F378 D1; ticket f378-01 builds it from the mock-up.
> 2. **The comment changes, the three-class rule stays**: The switched-off rule `.btn:is(.go, .build, .plain):disabled` is still needed without `border: 0`, because it has to outweigh `.btn.build` and `.btn.plain`, which come earlier in the file and weigh the same. Only its F364 comment is reworded to say so. A test comment in test_thread.py that names the old `border: 0` is reworded the same way.
>    Action: Card F378 D2, in f378-01.
> 3. **One developer ticket**: f378-01 (idea buttons keep their edges): about 2 lines of CSS, two reworded comments, and a new test that a lit Plant on an idea plate has a solid edge and Plant and build has the yellow one. It is small, unprotected and follows the F364 test, so it goes to a developer. It passes pre-flight.
>    Action: Queue f378-01 at approval.
> 4. **Mock-up and the page the review photographs**: The mock-up shows Today and Proposed of F364's Idea 2 plate with its real words. The changed buttons are outlined. The review takes a picture of /planning/f364, which still has a lit idea plate.
>    Action: Mock-up .softfield/cards/f378-mockup/idea-plate.html.
>
> Proposals:
> - F378: idea plate buttons keep their edges (plan)
> - F378: the idea plate, today and proposed (mockup)
