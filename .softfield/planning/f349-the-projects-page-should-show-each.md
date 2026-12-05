# F349: Projects page shows each app's database: size, tables, and files left over

The planning thread behind F349's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 08:16

> The Projects page should show each app's data folder (its database, size and tables, and any database file left over) and say when `[run] db` needs to name one. From F309's review.

## The lead, 2026-12-03 12:33

> I've drafted the plan for F349: two tickets, a mock-up with four states, and the card's Decisions. The tickets pass the ticket check. It builds on F346's fix to `look sql --app`, which is already ready to run.
>
> 1. **After F346, a database rarely needs naming**: F346, look sql --app finds the app's database from the app's own code, is ready and runs first. Once it's built, travel-companion reads stampu.sqlite3 because the app's code names it, with no `db` under `[run]`. So the 'needs naming' case only comes up when the code names neither file, or both. I'd still build the warning, but the row is mostly worth having for what it always shows: which file a lead reads, why that one, and what else is sitting in the folder.
>    Action: The plan's first ticket waits for F346's ticket, and the page uses the same reasoning as the look, so the two can't disagree (D1).
> 2. **Tables are read only when you open the row**: To list tables, the database has to be opened, and when the app is stopped that can mean copying the whole file. Doing that for every app each time the page loads would slow it down. The closed row only checks the files' names and sizes, which costs almost nothing. The tables and their row counts load the first time you open the row.
>    Action: D2: a new address for the opened part, fetched on the first open.
> 3. **Left-over files are shown, never moved from the page**: tabi.sqlite3 shows as 'Left over · not read', with its size and when it was last written. The page has no button to move or delete it: it's your data. When a look can't choose between two files, the row offers 'Plant and ask the lead to name it'. The lead then sets `db` under `[run]`, or moves the old file once you say so.
>    Action: D4 and D5 in the card doc.
> 4. **Mock-up: four states, with example sizes**: The mock-up shows four states: one database, a left-over file with the row opened, a database that needs naming, and an app with no database yet. The file names are real (from F309's review), but the sizes, dates and tables are examples, because a planning job can't list the app's data folder. The row looks like a small storage bay: each database file is a drum, the one the app uses is striped, and a left-over one has a dashed outline.
>    Action: The UI ticket names the mock-up as the picture to build. The review will photograph `/projects` before and after.
> 5. **F348 can use the same code**: F348, look sql --app <project> reads another project's app database by name, would use the same function that works out which file to read (D1). That makes F348 a small card once this one is built. It asks for something different, so it isn't a repeat.
>    Action: Nothing now. When F348 is planned, it builds on this card's function.
>
> Proposals:
> - F349: each app's data folder on the Projects page (plan)
> - F349 mock-up: each app's data folder on the Projects page (mockup)
