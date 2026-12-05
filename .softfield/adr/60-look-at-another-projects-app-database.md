# ADR 60: A look can read another project's app database, by its name

- **Status:** Accepted (by the owner, 2026-12-05)
- **Date:** 2026-12-03
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 56](56-jobs-can-look-at-a-projects-app-database.md) item 1 ("the project the job runs in"). Items 2 to 4 stand: the same file rule, never a write, every project that runs from the Projects page.
- **Evidence:** F309's review (2026-12-03): to ask about Stampu's data from a Softfield session, the owner has to start a job in travel-companion's repo, because `look sql --app` only reads the app of the repo it runs in.

## Decisions
1. **`softfield look sql --app <project> "<one SELECT>"`** reads the app database of the registered project with that name (the Projects page's name, `travel-companion`), with ADR 56's file rule, read-only open and authorizer. A bare `--app` still means the project the command runs in, so every job that uses it today works the same.
2. **Which names:** the projects in the machine's metrics database that aren't forgotten (archived ones included: their data is still there). An unknown or forgotten name is one plain line listing the names it knows, never a guess.
3. **Any job that may already `look`** (planner and review jobs, ADR 28) can name another project, as the owner can in a terminal. No new switch.

## Alternatives turned down
- **Only in the owner's terminal, not in jobs:** the runner can't tell the two apart without a new setting, and the owner's main use is a planner on a Softfield card ("from a Softfield session").
- **`cd` into the other repo first:** what the owner does today; a headless job can't, its Bash is limited to its prefixes.
- **A separate `--project` option:** one more word to remember; the owner asked for `--app <name>`.

## Consequences
- From any project's planner or review, every app's data is one command away. A planner on coaster-ranker could read Stampu's notes about people and quote them in a doc committed to coaster-ranker's repo. It only does so when asked about that data, and all of it already goes to the same Claude account (ADR 56's consequence, now across projects).
- `look sql --app "SELECT …"` (the query right after `--app`) keeps working: when the query is missing, the word after `--app` is the query.
