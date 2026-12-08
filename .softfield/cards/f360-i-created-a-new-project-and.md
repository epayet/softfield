# Milestone F360: Start it answers where it was pressed, and the page redraws itself

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f360-i-created-a-new-project-and-start`. Report: [`.softfield/reviews/f360-i-created-a-new-project-and.md`](../reviews/f360-i-created-a-new-project-and.md).
> Planted by the owner on 2026-12-05.

## Notes
I created a new project and after clicking start it I had little feedback that I worked it had a grey button. I had to refresh to see if it worked and it did. Shouldn't it say something like the runner will pick it or something. Or maybe the runner picked it super quickly because it was free but then it didn't update the project list automatically? This is for the new video game guide project

## What happened (from request 2153 and the code)
- 17:36:10 "Start it" posted the `new_project` request; the start script disabled the form and drew the dashed plate at the top of the list, out of sight of the button on a phone. Under the button, one 13 px line: "Asked: the runner will do it."
- 17:36:13 the runner, free, took it 3 seconds later. Within 5 s the line under the button became the runner's result, "set up in ~/projects/epayet/video-game-guide; its setup comes on M1's thread", in the same small plain text.
- Nothing redraws the list or the form after that: the dashed plate kept saying "on its way" at step 1 and Start it stayed grey until a reload. Archive and Pause already redraw on their done line (`projects.js`); the start request is the one that doesn't.

**The picture:** [`f360-mockup/start-answer.html`](f360-mockup/start-answer.html), Today / Proposed, on video-game-guide's start.

## Expected outcome
Pressing Start it answers where the owner pressed: a dashed slip under the button says it's on its way, and once the runner takes it the list redraws by itself (the new project's real plate, at step 2), the slip says what the runner did with a link to the first card, and the form is empty and open for another project. No reload.

## Done when
- On a phone, start a project at the foot of `/projects`: the slip shows under the button at once; within about 5 s of the runner taking it, the slip reads "Started", the list shows the project's real plate (no dashed plate left), and the form is empty and enabled.
- A start the runner refuses shows "Not started" with the runner's words, and the form opens again with the words kept.

## Decisions
- **D1. The answer is a slip under Start it, drawn from a `<template id="start-slip">` in `projects.html`.** It takes the place of today's bare request line: the `#start-sent` request line (`_partials/request.html`, unchanged: it still polls `/requests/<id>` every 5 s) sits inside the slip as its words. On the press, the slip is dashed ("on its way", the existing `--opus` dashed outline), tagged "Sent · <name>", with the setup stations at step 1, the way words and a link to the dashed plate at the top.
- **D2. The done line drives everything, in `projects.js`, beside the archive redraw.** On `htmx:afterSwap` of `#start-sent p.request.done`, redraw `#projects-order` from the page (the same `htmx.ajax` the archive branch uses, and only when no order is held unsent, as there), then find the new project as the `li.proj` whose `data-key` wasn't in the list before the press: the slip takes its name, its stations at step 2 and its "Answer on its first card →" link, and reads "Started · <name>". The form is reset and enabled.
- **D3. Refused or not found:** when no new `li.proj` appears, the slip reads "Not started", keeps the runner's words, has a `--fail` edge, and the form is enabled with the owner's words kept.
- **Builds on** the request poll (`_partials/request.html`), the archive branch's redraw in `projects.js`, the `stations` and `asked_plate` already on the page. No endpoint, table or setting; the start script's own "draw the plate on the press" stays. **Makes removable:** the `.projects-page .on-its-way` small-line rule, now used by `#start-sent` only (check with grep), goes in the same ticket.
- **Works with F275, "A project started from the Projects page goes first, not last":** until f275-01 lands the new plate is last, so the slip's link scrolls to the plate wherever it is, never says "#1".

## Tickets
| Ticket | Who | Waits for |
|---|---|---|
| f360-01-start-answers-in-place | developer | |

## Before and after
- `/projects`
