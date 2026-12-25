# F424: Read and edit a project's README from the Memory page

The planning thread behind F424's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 10:41

> allow reading and editing a project readme from the memory page

## The lead, 2026-12-24 12:20

> I drafted a plan with three tickets and a mock-up. It adds the README to the in-place editing already queued on F401, The Memory page could let me edit my own files.
>
> 1. **It builds on F401's editing**: F401, The Memory page could let me edit my own files, is ready but not built. It brings the Edit button, the box, Save, and the refusal when the file changed meanwhile. Its list of editable files leaves the README out, so this card adds it. The README's save and page tickets wait for F401's two tickets. The formatting ticket waits for nothing.
>    Action: Three tickets: the save (lead), the page (developer), the formatting (developer).
> 2. **The README sits apart, marked as for people**: The Memory page shows what every job is told, and no job is given the README. Mixed in with the rest, it would look like a place to instruct the agents. So it comes last in This project, under its own heading: "For people · no job is told this". A project without a README shows "No README yet: press Edit to write one".
>    Action: Look at Proposed in the mock-up.
> 3. **Risk: a README edit can turn Softfield's main red**: Three of Softfield's tests read its README: the commands it names must exist, the install steps must match, and its links must point at real files. The runner saves memory files without running tests, so one mistyped command would hold Softfield's line. I suggest that a README save runs only those three tests first. If they fail, nothing is saved, the page says why and your text stays in the box. A project turns this on with one new setting. Without it, a save goes straight through. I couldn't open your other projects' folders to see whether their tests read a README too.
>    Action: In the save ticket, with the setting turned on for Softfield.
> 4. **Reading it needs better formatting**: Formatted can't draw code blocks or tables today, and it makes every typed line its own paragraph. Softfield's README has seven code blocks and three tables, so it would read badly. The third ticket fixes this for every file on the page. Pictures show as their words only, so the page loads nothing from other sites.
>    Action: A separate developer ticket.
> 5. **Save doesn't publish it**: The runner writes the README on the project's main at its next pick, like any memory change. For a project linked to GitHub, it goes public with a later sign-off, not when you press Save. The page says so under the file.
>    Action: Nothing to do.
> 6. **One of your kept rules needs an exception**: Softfield's rules say a test never reads a file you change from the dashboard. Once the README is editable there, its three tests break that rule. I'd keep them, because they catch a renamed command that leaves the README wrong, and the check before saving removes the danger the rule was written for.
>    Action: > Change (softfield): A test never reads a file I change from the dashboard → A test never reads a file I change from the dashboard (project.md, the board order, cards), because my edit could then turn main red; it builds its own copy in a temporary folder. The one exception is the README, whose tests run before my edit is saved. (owner, 2026-12-24, from F424's thread)
>
> Proposals:
> - Read and edit a project's README from the Memory page (plan)
> - The README at the end of This project (mockup)

## The owner, 2026-12-25 09:42

> Too many check for a reqdme I don't want a thing that automatically check what I put on my readme

## The lead, 2026-12-25 09:51

> I took every README check out of the plan: what you write is saved as you wrote it. F401's editing is now built, so F424 can start as soon as you approve it.
>
> 1. **Nothing checks your README**: The check before saving is gone, and so are its setting and its "not saved" message. A save writes your text as it is, even with a made-up command or a broken link. Two refusals stay because they protect your text, not judge it: when the file changed after you opened it, and when the box is empty. Every file you edit on that page has both.
>    Action: The save ticket is rewritten and is simpler. The mock-up no longer shows the refused check.
> 2. **Softfield's own README tests go too**: Three of Softfield's tests read its README: the commands it names, its install steps and its links. If they stayed, an edit they dislike would turn main red and hold Softfield's line, which is an automatic check by another route. The cost is that when a command is renamed, nothing will tell you the README still has the old name. I think that's a fair price for a page you write yourself. The check of the links in the docs folder stays.
>    Action: The same ticket removes them, so they are gone before the page can edit the README.
> 3. **One general check still sees it: passwords**: Before anything goes to GitHub, the runner looks for passwords and keys in everything it is about to send, the README included. It never blocks a save, only the send to GitHub. I'd keep it, because a key published by mistake can't be taken back.
>    Action: Nothing changes.
> 4. **Your other projects may have README tests of their own**: I can't open their folders from here, so I don't know. If one has such a test, a README edit could turn that project's main red.
>    Action: If that happens, I suggest removing that test, as here. No ticket until one shows up.
> 5. **The rule to keep, in place of my last suggestion**: Drop the rule change I suggested last time: it made the README an exception that is tested before saving. This one says the opposite and adds the README to the files no test reads.
>    Action: > Change (softfield): A test never reads a file I change from the dashboard → A test never reads a file I change from the dashboard (project.md, the board order, cards, the README); it builds its own copy in a temporary folder. Nothing automatically checks what I write in a README, because its words are mine. (owner, 2026-12-25, from F424's thread)
>
> Proposals:
> - Read and edit a project's README from the Memory page (plan)
> - The README on the Memory page, Today and Proposed (mockup)
