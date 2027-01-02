# Milestone F348: look sql --app <project> reads another project's app database by name

> **State:** done · **Area:** factory · **Origin:** review · **From:** F309 · **Edited:** no
> **Status: done.** Signed off by the owner on 2027-01-02. Base: git tag `f348-from-a-softfield-session-i-want-start`. Report: [`.softfield/reviews/f348-from-a-softfield-session-i-want.md`](../reviews/f348-from-a-softfield-session-i-want.md).
> Planted by the owner on 2026-12-03.

## Notes
From a Softfield session, I want `look sql --app travel-companion` to read another project's app database by name, so I can ask about Stampu's data without starting a job in its repo. From F309's review.

## Goal
From Softfield's repo, `softfield look sql --app travel-companion "SELECT name FROM sqlite_master"` prints Stampu's tables, as the same look without the name does in travel-companion's repo.

## Decisions
- **D1. The command's shape.** `--app` takes an optional project name: `look sql --app NAME "<SELECT>"` and `look sql "<SELECT>" --app NAME` read NAME's app; a bare `--app` reads this project's app, as today. Because argparse gives `--app` the next word, `look sql --app "<SELECT>"` arrives with no query: then that word is the query and the app is this project's. The rule is "query missing → the `--app` word is the query", never a guess on what the word looks like.
- **D2. Which project.** The name is looked up in the machine's metrics database (`config.machine_metrics_db()`) with `metrics.projects_in_order` (not forgotten; archived included), and its `repo` goes to `look.app_sql` unchanged. Unknown name: a `LookError` line listing the known names. A project whose repo or stack is missing gets `app_database`'s own refusal.
- **D3. Where.** A new `look.app_sql_named(db, name, query)` (or the same in `app_sql` with a name) in `runner/look.py`; `runner/cli.py` only parses and calls. The planner's and review's briefs that mention `--app` (`runner/prompts.py`, `runner/planner.py`) add "`--app <project>` for another project's".
- **D4. Built on and removable.** Builds on `app_sql`/`app_database` (ADR 56, F346, Look sql --app finds the app's database from the app's own code) and the projects table. Nothing becomes removable.
- **D5. Waits for ADR 60** (it amends ADR 56 item 1) and for f346-01, which changes `app_database` in the same file.

## Tickets
- `f348-01-look-at-another-app-by-name` (lead: `runner/` is protected), test-first.

## Before and after
No page changes: this is a command's output only.
