# F335: README: start commands first, what makes Softfield different, and pictures

The planning thread behind F335's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:58

> Plan this card.

## The owner, 2026-12-26 11:58

> Also move the important commands for someone new high in page

## The lead, 2026-12-26 15:43

> The plan is two tickets, and the README's new top is written out in the card's doc for you to change. The start commands move from line 57 to right under the opening sentence.
>
> 1. **The commands for someone new go first**: They sit right under the opening sentence: install, setup, init, create, run, dashboard, each with a few words on what it does. They are written there only, and the Install section keeps the explanations.
>    Action: First ticket.
> 2. **The safety warning moves up with them**: Today a reader meets the warning before the commands. With the commands first, they could install before learning that agents run with their rights and that the dashboard has no password. So one line says it just under the commands.
>    Action: In the first ticket.
> 3. **Your ten points become seven**: Ten separate points read like a feature list, so I grouped them:
> - control, with the phone
> - mock-ups with ADRs
> - your taste
> - improving itself and your projects
> - local first, with new projects
> - one subscription
> - choosing the agents
>
> I kept one point you didn't list, because it is the hardest for other tools to copy: a program, not a model, decides what gets merged.
>    Action: Read the draft in the card's doc and tell me what to reword.
> 4. **Three claims are toned down to stay true**: - **Local first:** your files stay on your computer, but Claude still reads the code it works on.
> - **Configurable agents:** you choose who writes and checks the code, but the lead is always Claude.
> - **Improves itself:** you accept each change to how it works.
>
> The draft says it this way.
>    Action: Nothing, unless you want bolder words.
> 5. **Pictures of the dashboard**: I recommend three: the Overview and the Board on a computer, and a planning thread on a phone. The repo is public, so they show Softfield's own project only. A small script takes them, so they can be taken again when the pages change.
>    Action: Second ticket. Choose in the plan below.
> 6. **Which projects to show as built with it**: I recommend Softfield alone for now, with its numbers: more than 250 cards finished since late September, and about 400 merged tickets written by the model on your own computer. Your other projects are personal, and I couldn't check which have a public repo.
>    Action: Choose in the plan below.
>
> Proposals:
> - Start commands first, seven points on what makes Softfield different, and pictures (plan)

## The lead, 2026-12-26 18:46

> Approved by the owner on 2026-12-26: approved plan/f335: queued f335-01-readme-start-and-difference, f335-02-pictures-in-the-readme; F335 goes last on the board

## The owner, 2026-12-27 08:53

> Remove the barely tried on other computer. I can't see images from our memory markdown preview? Phrase a bit less strong that Claude is mandatory. It might be now but in another setup a good local model might act as a lead, in fact let's plant this separately. We cans till say that we make good use of the subscription and it can work Claude only too, still local first. Part of what makes it different is the ability to control from a phone and leave the factory on and get notifications. I wouldn't call it what makes it different but what makes it unique instead or key points or something let's not claim it's different that anything else in the world but we should highlight the cool stuff. Maybe highlights? What's the doc not installed in package thing, should we solve that? What are docs compared to other files? Generally I wonder if the readme cam be shorter

## The lead, 2026-12-27 09:06

> The draft of the whole README is in the card's doc, for you to reword. Three tickets, a mock-up and two ideas to plant follow from your message.
>
> 1. **The README can be about a third as long**: It has 324 lines today and the draft has about 110. It keeps the start commands, the highlights, the pictures, how it works in five lines and what you need. The rest moves to one new page, `docs/guide.md`: setup's questions, the first project, everyday commands, settings, always on, updating and uninstalling.
>    Action: A ticket. Read the draft in the card's doc and tell me what to reword.
> 2. **It is called "Highlights", and the phone comes first**: The first highlight is now: leave the factory on, get a notification when something needs you, and steer from your phone. It also says the dashboard opens on your phone at home only, while notifications arrive anywhere. "What Softfield is" gets the same heading and stops claiming things about other tools, except in its dated comparison, which only states facts.
>    Action: In the same ticket.
> 3. **"Barely tried on another computer" goes**: It is said twice, under "Status" and under "Known gaps". Both sections go: the missing docs are solved below, and the note that review pictures need an extra install moves to the guide.
>    Action: In the same ticket.
> 4. **Claude is softer in the highlights, but stays in "What you need"**: The highlights now say Softfield makes good use of one subscription, can run on Claude alone, and lets a local model write the code first. "What you need" still lists Claude Code, with "today the lead runs on it". I'd keep that line: without Claude nothing works yet, and a newcomer would get stuck at `softfield init`.
>    Action: In the same ticket.
> 5. **A local model as the lead is its own idea**: I found no card that asks for it, so I wrote it as one to plant, with its open questions. The main one is quality: the local model passes 18% of difficulty 4 tickets at its first attempt, and planning and reviewing are harder than that.
>    Action: Plant it below.
> 6. **What `docs/` is, compared with the other files**: - **`docs/`** is for people: what Softfield is, how it works, the phone's steps.
> - **`runner/instructions/`** is what the factory tells its agents. It is installed with Softfield.
> - **`.softfield/`** is this project's own cards, decisions and tickets. It is not installed.
>
> Only one page of `docs/` is read by jobs, the workflow, and it is already installed.
>    Action: Nothing.
> 7. **Docs missing from the install: fix one link, don't ship them**: People read these pages on GitHub, so installing them gains little. One place does send you to a page an installed copy lacks: `softfield doctor`, for the phone notifications. It will give the page's web address instead, and the README stops listing this as a gap.
>    Action: A small ticket.
> 8. **Why the Memory page shows no pictures**: F424, Read and edit a project's README from the Memory page, chose to show every picture as its words, so that the page never loads anything from another site. That reason doesn't apply to pictures kept in the project, so those will be drawn. A picture on another site stays as its words.
>    Action: A ticket, and a mock-up with simple drawings in place of the real pictures. I couldn't open it in a browser.
> 9. **"How it works" in the docs is out of date**: The short README sends more people to `docs/how-it-works.md`. Its results stop at the first milestone, and it says the lowest ticket number goes first, while your board's order decides. It isn't what you asked for here, so I kept it out of this plan.
>    Action: Plant it below.
>
> Proposals:
> - F335: a short README with Highlights, a guide page, and the README's pictures on the Memory page (plan)
> - The README's pictures on the Memory page (mockup)
> - Let a good local model be the lead, so Softfield can run without Claude (seed)
> - Bring docs/how-it-works.md up to date, and shorter (seed)
