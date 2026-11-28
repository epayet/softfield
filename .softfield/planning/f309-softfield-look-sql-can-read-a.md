# F309: Planning and review jobs can read a project's app database, read-only

The planning thread behind F309's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-26 09:10

> softfield look sql can read a project's app database too, read-only, for planner and review jobs (Stampu's stampu.sqlite3 in the data folder the Projects page's Run uses), so the lead looks at the real data before guessing. First use: M14 on travel-companion, why an ask's ideas have no photos

## The lead, 2026-11-26 11:56

> I've drafted F309 as one lead ticket plus a short ADR that has to be accepted first. I couldn't open Stampu's data folder or travel-companion's files from here, which is the same gap this card closes.
>
> 1. **How it works**: The same read-only reader gets one flag: softfield look sql --app "<one SELECT>". It opens the app database of the project the job runs in, so the M14 planner, running in travel-companion, reads Stampu's own file. SQLite itself refuses anything but reads, the same protection the factory's own database has. Jobs already have permission for softfield look, so no job's permissions change.
>    Action: Ticket f309-01 (lead), one ticket of about 25 minutes.
> 2. **Which file: found, not configured**: Stampu's database is ~/.local/share/softfield/data/travel-companion/stampu.sqlite3, in the data folder Run gives the app. The look takes the only SQLite file in that folder, so nothing needs changing in travel-companion's files. A project with several can name one with a line in its project.toml. If there's no file, or several, the look says so in one line and never guesses.
>    Action: In f309-01 (decision D2).
> 3. **A risk: Stampu's container may own the files**: Stampu is writing to its database while it runs, and Docker may have created the files as another user. A read-only open can then fail on SQLite's side files. In that case the look copies the database into a temporary folder, reads the copy and deletes it. It never writes in the app's folder and never pretends the file isn't changing.
>    Action: In f309-01 (decision D3), tested on a database that is being written to.
> 4. **Privacy: every project that runs from the Projects page, or only the ones you switch on?**: Planning and review jobs would see everything an app keeps, and it goes to Claude. For Stampu that includes your notes about people. Wardrobe-teller holds someone else's preferences too. My recommendation is (a) every project that runs from the Projects page, with nothing to switch on: they're all your apps on your machine, and a job only looks when it needs to. (b) Only projects that name their database in project.toml: one line per project as consent, but you'd have to remember it, and Stampu would need a one-line ticket first.
>    Action: Answer (a) or (b). The ADR and ticket are drafted as (a).
> 5. **Needs an ADR because it widens what jobs can read**: ADR 28 says look sql reads only the factory's own database. ADR 56 widens that to the project's app database and keeps everything else in ADR 28: the same jobs, only on demand, writing nothing. Ticket pre-flight refuses f309-01 until ADR 56 is accepted.
>    Action: Accept ADR 56 from this thread's proposal, then Approve the plan.
> 6. **M14 can use it straight away**: Once this is merged, the M14 planner reads Stampu's asks and ideas for your Lille ask, and that first real read is the proof it works. M14's plan stays as it is: its photo-search record (m14-04) is still needed, because today nothing stores what each search asked or got back. Placing F309 near the top of the board gets it to M14 within the hour.
>    Action: Drag F309 up on the board after approving.
> 7. **No mock-up**: Nothing on any page changes: it's a command only the planning and review jobs use.
>    Action: Nothing.
>
> Proposals:
> - ADR 56: Planning and review jobs can look at a project's app database (adr)
> - F309: read a project's app database (plan)
