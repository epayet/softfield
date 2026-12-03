# F346: look sql --app finds the app's database from the app's own code

The planning thread behind F346's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 08:09

> `softfield look sql --app` refused to run because an old tabi.sqlite3 sits beside stampu.sqlite3; it should read the database the app's settings name instead of asking the project to repeat it. From M22's review.

## The lead, 2026-12-03 12:26

> I drafted one lead ticket so that `look sql --app` reads the database the app's own code names, plus the card's decisions. The ticket passes pre-flight. I couldn't open travel-companion from here, so the ticket's tests use a stand-in repo, and the final check on Stampu is in point 3.
>
> 1. **Read the file the app's code names**: The look can't import or run the app's settings without depending on how each project is built. But whatever the setup (Django settings, an env file, Compose), the database's name is written in a file tracked at main. So when the data folder holds several database files and `[run] db` is unset, the look searches main's code and config for each file's name. It reads the one file whose name appears there. `stampu.sqlite3` is in Stampu's settings, and `tabi.sqlite3` should no longer appear in its code.
>    Action: Ticket f346-01-the-app-names-its-database (lead, because runner/ is protected).
> 2. **Docs and notes don't count**: A card, README or .gitignore can still mention the old name. The search leaves out *.md, .softfield/, docs/ and ignore files. If no file is named, or more than one, the look still refuses as today, and the message adds which names it found in the code. `[run] db` still wins over the code, for an app that builds the name at run time.
>    Action: Part of the same ticket (card decisions D1 and D2).
> 3. **Risk: Stampu's code may still mention tabi.sqlite3**: If Stampu kept a rename step in its code that names tabi.sqlite3, both files are named and the look still refuses. I couldn't check: this job can't read travel-companion. Then the quickest fix is the one F309's review proposed: move `tabi.sqlite3` and its -wal and -shm into a backups folder. That moves your data, so it stays your call.
>    Action: None now. The review checks it on the real Stampu.
> 4. **The look says what it left out**: When it had to choose, the output ends with one line in brackets, like the lines that say what was cut. For example: `(read stampu.sqlite3, named in config/settings.py; also in the data folder: tabi.sqlite3)`. A planner then knows the old file exists and isn't misled by it. With one file in the folder, the output doesn't change.
>    Action: Part of the same ticket (D3).
> 5. **F349, the Projects page should show each app's data folder**: When F349 shows that a project's database needs naming, it should call the same `app_database` this ticket changes. Otherwise the page would warn about travel-companion when the look no longer does.
>    Action: Nothing now. F349's plan will build on f346-01.
>
> Proposals:
> - look sql --app reads the database the app's code names (plan)
