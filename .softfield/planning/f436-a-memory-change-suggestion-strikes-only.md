# F436: A memory suggestion shows the whole line it replaces, and what changes

The planning thread behind F436's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:19

> A memory change suggestion strikes only the top line I think rather than everything it suggest replacing so it's hard for me to compare and see if the suggestion is better. Also the action button is 'change' which is ambiguous meaning doing the change or change the suggestion like edit

## The lead, 2026-12-25 09:33

> Both of your complaints hold up, and I found a bug behind one of them. I've drafted a mock-up and three tickets. The mock-up hasn't been opened in a browser, because this job can't open one.
>
> 1. **You're right: only the old line's first words are struck**: The lead quotes just the start of the line, enough to find it, and the page strikes only that. Pressing Change replaces the whole line, so part of what you lose is never shown. The plan reads the real line from the file and shows two boxes, "Now" and "Would become". They are stacked on a phone and side by side where they fit.
>    Action: Tickets f436-01 and f436-03, built from the mock-up
> 2. **Only the words that differ are marked**: You suggested striking everything that gets replaced. I'd strike only the words that go and highlight the new ones, because most suggestions keep most of the line. In the one waiting from F420's review, only six words of a long line go. If the line is mostly rewritten, all of it is struck. The cost is that both boxes show plain words, without bold.
>    Action: Ticket f436-02
> 3. **The button says "Use the new line"**: With Edit open, it says "Use my words". This replaces part of what you chose on F180, where "Keep" became the verb because "Keep" was confusing on a Forget. Remember and Forget keep their verbs, since those are clear.
>    Action: Part of ticket f436-03
> 4. **One of the two suggestions waiting now would fail**: The one from F420's review, "Show what the owner asked for at once", would be refused if you pressed Change today. The line in the file is in bold, the suggestion quotes it without the bold, and the runner finds no match. Nothing would be damaged. After the fix, the runner also finds a line when only the bold or code marks differ.
>    Action: Ticket f436-01; leave that suggestion waiting until it's built
> 5. **A suggestion that can't work says so before you press**: If the old line has been changed or removed since, the suggestion says it can't be done and why. It then offers only Ask the lead and Drop. Today you find out only after pressing.
>    Action: Part of ticket f436-03
> 6. **Forget gets the same fix**: A Forget also strikes only the first words today, although the whole line goes. It will show the whole line struck.
>    Action: Part of ticket f436-03
>
> Proposals:
> - Now and Would become, on the Memory page (mockup)
> - Show the whole line a suggestion replaces, and what changes (plan)
