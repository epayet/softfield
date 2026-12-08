# F361: No stack plant on the Projects page while the lead is setting a project up

The planning thread behind F361's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 17:41

> I shouldn't be suggested to plant a card for the docker stack on the project page if the project is still currently being setup by the lead and is not fully setup yet

## The lead, 2026-12-08 01:31

> I've drafted one small developer ticket: the Projects page will stop offering the stack plant while the lead is still setting a project up. The ticket passes the pre-flight check.
>
> 1. **Why you saw it**: The Projects page offers "Plant and ask the lead for a stack" on any project without a stack. It doesn't check whether that project is still being set up, so video-game-guide showed it while the lead's setup was still running. That was too early: setup builds the stack itself for an app with pages (step 5 of the setup steps). Planting it then could also have made a second card for the same work.
>    Action: One developer ticket: the stack row is hidden while a project is being set up.
> 2. **When the row comes back**: Once setup ends, the row shows again only if the project still has no stack. A pageless project (a command-line tool, for example) has no stack after setup either, so it will still be offered the plant. I'm leaving that out of this card. If it bothers you, plant this: "Don't offer a stack plant on a project its ADR 00 says has no pages."
>    Action: Nothing now.
> 3. **No mock-up**: This brings back the look F122, New project from the Projects page, already meant: its picture of a project being set up has no app row. The live page also already hides Pause and Archive at that stage. Only one row goes, so I didn't draw a mock-up. Ask if you want one.
>    Action: Nothing.
>
> Proposals:
> - F361: no stack plant while a project is being set up (plan)
