# F402: A kept memory line links to the review, thread or report it came from

The planning thread behind F402's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-17 09:42

> Each kept memory line could show the reviews and replies that followed it, so I can see whether a preference actually changed the factory's work. From F180's review. -- i'm not so interested in that, unless there's a nice way to do it. at the very least, if it says 'from m18's planning thread' or something, there should be a link to it

## The lead, 2026-12-17 10:43

> I'm recommending we skip the "what followed" idea and just link every "from …" note on the Memory page. I drafted one ticket for it, and it passes the ticket checks.
>
> 1. **Showing what followed a line: I'd drop it**: There isn't an honest way to do it cheaply. Every kept line goes into every brief, and nothing records which job read or acted on which line. 'The reviews after this line's date' would list every review since then, whether the line mattered or not. Your 'unless there's a nice way' doesn't apply, because I can't see one.
>    Action: Nothing. It's in the card doc under 'Ruled out', with the reason.
> 2. **Today only 'from F290's review' links**: On the Memory page, a kept line ends with where it came from. Only the review form is a link, to the card page. 'from M18's thread' (travel-companion; your lines from m18 and m45 are like this), 'from F388's thread' and 'from the report of 2026-11-23' are plain text. The waiting suggestions' plates don't link either. The review link is also built twice, once for Formatted and once for Raw.
>    Action: Ticket f402-01: one function turns each source into a link. A review goes to the card page, a thread to that thread's page, a report to that week's report. Formatted, Raw and the plates all use it, and the two copies go.
> 3. **A link never guesses the project**: Card keys are only unique inside one project. Two projects could both have an M18, and a line in your owner.md doesn't say which project it came from. Today's review link picks the page's project first, which can point to the wrong card. With the change, a line in a project's file links into that project. A line in your own files links only when exactly one project has that card, and otherwise shows no link. A waiting plate knows its exact reply, so its link is always right.
>    Action: Part of f402-01 (D2). Nothing new is written into the lines, so they stay as short as they are.
> 4. **Bug found: the general thread would be named wrongly**: A suggestion from the general planning thread would be kept as 'from GENERAL/M12's review'. The code that words the source only recognises card keys. No such line exists yet.
>    Action: In f402-01 it reads 'from the general thread' and links to that thread.
> 5. **'from the backfill' stays plain**: The backfill is a file with no page on the dashboard, so there is nothing to link to.
>    Action: Nothing.
> 6. **No mock-up**: The words and their place stay the same; they just become links, drawn like today's review links. Nothing moves or changes colour. Ask if you'd like a picture anyway.
>    Action: Nothing.
> 7. **One lead ticket, about $0.60**: One of the files it changes is in the runner, which developers can't touch. It's small, so Sonnet does it: about $0.60 at this difficulty lately.
>    Action: f402-01, queued in this card's place on the board once you approve.
>
> Proposals:
> - F402: memory lines link to where they came from (plan)

## The lead, 2026-12-19 12:42

> Approved by the owner on 2026-12-19: approved plan/f402: queued f402-01-memory-sources-link; F402 goes last on the board

## The owner, 2026-12-25 09:19

> Ok but if I'm on the review itself there is no need to link to where I am, could drop the link. This is more useful from the memory page

## The lead, 2026-12-25 09:35

> You're right, and one small follow-up ticket does it.
>
> 1. **The link goes, except on the Memory page**: Agreed. A review, a thread or a weekly report only shows suggestions written on that same page, so the link there always leads back to where you are. The words "from F402's review" stay as plain text. On the Memory page, the links stay on both the waiting suggestions and the kept lines.
>    Action: Ticket f402-02, for a developer: it's small and unprotected.
> 2. **No mock-up**: The same words stay in the same place and only stop being a link.
>    Action: Nothing.
>
> Proposals:
> - A suggestion's source links on the Memory page only (plan)
