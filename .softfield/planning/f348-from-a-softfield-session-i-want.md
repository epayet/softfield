# F348: look sql --app <project> reads another project's app database by name

The planning thread behind F348's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 08:16

> From a Softfield session, I want `look sql --app travel-companion` to read another project's app database by name, so I can ask about Stampu's data without starting a job in its repo. From F309's review.

## The lead, 2026-12-03 12:30

> I drafted ADR 60 and one lead ticket. They wait for you to accept the ADR, because it widens ADR 56 (Jobs can look at a project's app database), which you accepted earlier.
>
> 1. **This changes a rule you accepted, so it needs an ADR**: ADR 56 (Jobs can look at a project's app database), item 1, lets `--app` read only the app of the project the job runs in. Reading another project's app by name changes that rule, and it touches privacy: a planner on any project could read Stampu's notes about people. So I drafted ADR 60, and the ticket waits until you accept it.
>    Action: Accept ADR 60 on its page if you agree.
> 2. **The hidden cost: one app's data can end up in another project's repo**: Every planner and review job can already run `look`, so each could read every app, not only your Softfield sessions. A planner on coaster-ranker could quote Stampu's data in a doc it commits there. I still recommend no extra switch: the runner can't tell your terminal from a job without a new setting, your main use is a planner on a Softfield card, and all this data already goes to the same Claude account. The ADR says so plainly under its consequences.
>    Action: Written into ADR 60 items 1 and 3 and its consequences.
> 3. **The command keeps today's form working**: `--app` takes an optional project name: `--app travel-companion "SELECT …"` and `"SELECT …" --app travel-companion` both work. A bare `--app` still reads this project's app. Today jobs write `--app "SELECT …"`, and the parser takes that query as the name. So when no query is left, the word after `--app` is used as the query. Nothing has to guess whether a word looks like a name. Names come from the projects table: forgotten projects are refused, archived ones are read. An unknown name gets one line listing the names it knows.
>    Action: Card decisions D1 and D2, built by ticket f348-01.
> 4. **It runs after F346, Look sql --app finds the app's database from the app's own code**: F346's ticket changes the same function, `app_database` in `runner/look.py`, so f348-01 depends on it. This avoids a merge conflict, and once both are in, the look you asked for skips Stampu's old `tabi.sqlite3`.
>    Action: depends_on: f346-01-the-app-names-its-database.
> 5. **No mock-up**: Only a command and its output change. No dashboard page shows anything new.
>    Action: None.
>
> Proposals:
> - ADR 60: A look can read another project's app database, by its name (adr)
> - F348: look sql --app <project> (plan)
