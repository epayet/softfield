# F318: One Jinja macro for the Projects page's plant-and-ask button and its words

The planning thread behind F318's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-28 20:56

> Simpler: the plant button and its on-its-way line are written out three times (twice in factory_dashboard/templates/projects.html and once in _partials/app_row.html); one small Jinja macro taking the project, the value and the label would save about 8 lines and keep the wording from drifting apart. From F297's review.

## The lead, 2026-11-30 21:20

> I drafted one small developer ticket that puts the plant button in one shared macro file. It covers more copies than your note counted. Nothing on the page changes, so there's no mock-up.
>
> 1. **It's four buttons and six copies of the sentence, not three**: The button is written out four times: in Needs you, in each of the two "No stack yet" rows in projects.html, and in app_row.html. The sentence "On its way: the runner plants it and asks the lead at its next pick" is also written two more times, as the line a sent request shows after a reload. The macro covers all of them, so the saving is nearer 20 lines than 8.
>    Action: Ticket f318-01-one-plant-button
> 2. **Two macros, one file**: Your macro, plant_ask(project, value, label), draws the button and the box where its answer lands. A second one, plant_way(), draws the sentence a sent request shows. Both live in a new _partials/plant_ask.html, the same way _partials/allowance_bar.html is shared today. This way the sentence is written in one place only, which is what stops the wording drifting apart.
>    Action: D1 in the card doc
> 3. **The same "No stack yet" row is written twice**: projects.html draws the same "No stack yet: the factory can't run it." row in two branches. Merging them into one condition saves more than the macro does, so I put it in the same ticket.
>    Action: D2 in the card doc
> 4. **It waits for F284, I find the Docker run buttons**: Two of F284's ready tickets, f284-02 and f284-03, rewrite app_row.html. Running this cleanup first would only make their merge harder. A cleanup has no hurry, so it waits for f284-03.
>    Action: depends_on f284-03-logs-in-the-plate
> 5. **No mock-up: the page doesn't change**: This only tidies the template code. The page shows the same thing before and after, and the existing tests already check the button's words and what it sends.
>    Action: Nothing
> 6. **A developer builds it**: The ticket is small, touches no protected files and follows a pattern already in the code, so it goes to a developer.
>    Action: agent: developer
>
> Proposals:
> - F318: one macro for the plant-and-ask button (plan)
