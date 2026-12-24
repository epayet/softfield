# F421: Clean-ups from reviews

The planning thread behind F421's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 10:58

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-24 12:26

> Two tickets drafted for this card. The third clean-up is already queued on another card.
>
> 1. **The first clean-up is already queued on another card**: Checking in one place whether a folder holds the factory's code is also the second note of F419, Clean-ups from reviews. Its ticket is ready. The two other notes are only here, so I kept both cards rather than merging them.
>    Action: Nothing to add: f419-02-one-check-for-the-factorys-code does it.
> 2. **The gates are listed once, in the workflow page**: Step 5 of the how-it-works page becomes one sentence with a link. Nothing is lost: the workflow page names every gate the code runs, in the same order and with more detail. An existing test already checks that the linked page exists.
>    Action: f421-01-gates-listed-once, for a developer.
> 3. **One reader for project.toml, but it saves about 7 lines, not 20**: The shared reader costs about 12 lines itself, and two of the six functions must keep their own fallback because they never fail. I still recommend it: today the six handle a broken file in different ways, and one reader ends that.
>    Action: f421-02-one-reader-of-project-toml, for the lead, since the runner's code is protected.
> 4. **One small change in behaviour comes with it**: Some unreadable project.toml files give a raw Python error today. For example, one that isn't saved as UTF-8 crashes the lookup of the project's name. After this, the name falls back on the folder's name, and the settings that can't be read give an error naming the file. A missing file is treated as today.
>    Action: Part of f421-02, with a test for each of the six functions.
>
> Proposals:
> - Clean-ups from reviews: the gates listed once, project.toml read once (plan)
