# F360: Start it answers where it was pressed, and the page redraws itself

The planning thread behind F360's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 17:40

> I created a new project and after clicking start it I had little feedback that I worked it had a grey button. I had to refresh to see if it worked and it did. Shouldn't it say something like the runner will pick it or something. Or maybe the runner picked it super quickly because it was free but then it didn't update the project list automatically? This is for the new video game guide project

## The lead, 2026-12-08 01:30

> I've drafted the fix: a mock-up, the plan on the card and one developer ticket. Your second guess was right: the runner took the request 3 seconds after you pressed Start it, and the page never redrew.
>
> 1. **What happened: the runner took it in 3 seconds, the page never noticed**: Your start of video-game-guide reached the runner at 17:36:10 and was done at 17:36:13: it was free, so it made the folder at once. The page did say something under the button, but only as one small line. First it read "Asked: the runner will do it.", then the runner's "set up in ~/projects/epayet/video-game-guide; its setup comes on M1's thread". After that nothing redrew. The dashed plate at the top of the list, which you couldn't see from the button on a phone, kept saying "on its way" at step 1. Start it stayed grey until you reloaded. Pause and Archive already redraw when the runner answers; Start is the one that doesn't.
>    Action: Fixed by the plan below.
> 2. **"The runner will pick it" alone isn't enough: the answer goes where you pressed**: Better wording on its own wouldn't have helped: a line already said it, and it was too small to notice. When you press, a slip appears right under Start it. It has the hazard-striped edge, the four setup steps at step 1, "On its way: the runner makes its folder at its next pick. Seconds when it is free; after the job it is running otherwise", and a link up to the project's plate. When the runner takes it, the slip reads "Started · video-game-guide" at step 2, shows the runner's own words and links to "Answer on its first card →". The list redraws by itself with the real plate, and the form is empty and open for another project. If the runner refuses (say the name was taken meanwhile), the slip reads "Not started" with a red edge and the runner's reason, and the form opens again with your words kept.
>    Action: Mock-up f360-mockup/start-answer.html; ticket f360-01.
> 3. **One developer ticket, no new endpoint**: It builds on what the page already has: the request line that checks every 5 s, the redraw Archive already uses, and the setup steps. The page finds the new project as the one plate that wasn't in the list before you pressed, so it works whether or not you typed a name. It also removes the old small-line style, which nothing else will use.
>    Action: f360-01-start-answers-in-place (developer), runnable at once.
> 4. **Works with F275, "A project started from the Projects page goes first, not last"**: F275's runner half (f275-01) is still ready, so until it lands a new project is placed last. That's why the slip's link goes to the plate wherever it sits and never says "#1". No change needed either way.
>    Action: Nothing.
>
> Proposals:
> - Start it answers in place (mockup)
> - F360: Start it answers where it was pressed (plan)
