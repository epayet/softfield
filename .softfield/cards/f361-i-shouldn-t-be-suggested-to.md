# Milestone F361: No stack plant on the Projects page while the lead is setting a project up

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f361-i-shouldn-t-be-suggested-to-start`. Report: [`.softfield/reviews/f361-i-shouldn-t-be-suggested-to.md`](../reviews/f361-i-shouldn-t-be-suggested-to.md).
> Planted by the owner on 2026-12-05.

## Notes
I shouldn't be suggested to plant a card for the docker stack on the project page if the project is still currently being setup by the lead and is not fully setup yet

## Plan (2026-12-08, planning room)
- **Why:** the Projects page offers "Plant and ask the lead for a stack" on every project without `[run]`, including one whose setup job is still running (video-game-guide on 2026-12-05). Its setup writes the stack itself (bootstrap step 5, for a project with pages), so the offer was early and could make a second card for the same work.
- **No mock-up:** this restores the look F122 already meant: its setting-up plate (`.softfield/cards/f122-mockup/projects-new.html`) has no app row, and the live plate already hides Pause and Archive while setting up.

## Decisions
- **D1: no stack row while setting up.** `project_cards` (`factory_dashboard/projects.py`) leaves `stack_plant` and `stack_asked` empty while the project's `paused` is `metrics.SETTING_UP`. The row returns on its own once setup ends without `[run]`.
- **Builds on:** the setting-up state the plate already reads. **Makes removable:** nothing.

## Tickets
| Ticket | Who | Waits for |
|---|---|---|
| f361-01-no-stack-plant-while-setting-up | developer | |
