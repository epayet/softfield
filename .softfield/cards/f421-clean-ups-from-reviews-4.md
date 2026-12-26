# Milestone F421: Clean-ups from reviews

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F377 · **Edited:** no
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: `factory_dashboard/sheet.py`, `card.py` and `reports.py` each check by hand that a folder holds `runner/loop.py` and `factory_dashboard/app.py`, as `factorys_own` in `runner/planner_job.py` already does; call that one function and save about 12 lines. From F377's review.
- Simpler: in docs/how-it-works.md, replace the list of gates in step 5 with one sentence and a link to the list in docs/workflow.md, so the two can't disagree again; it saves about 13 lines. From F332's review.
- Simpler: in runner/config.py, six functions (project_name, project_main, project_stacks, project_checks, project_shots, project_run) each open and parse project.toml with their own error handling; one helper that returns a table saves about 20 lines. From F121's review.

## Expected outcome
The gates are listed in one place, `docs/workflow.md`, and a project's `project.toml` is opened in one place in `runner/config.py`. Nothing the factory does changes, except that a `project.toml` that can't be read is always reported the same way.

## Done when
- step 5 of `docs/how-it-works.md` is one sentence and a link to the list in `docs/workflow.md` (f421-01)
- the six functions of `runner/config.py` read `project.toml` through one helper, and each still answers as today when the file is missing or broken (f421-02)
- the first note is done by f419-02-one-check-for-the-factorys-code, on F419, Clean-ups from reviews
- all gates pass

## What I found (2026-12-24)
- **Repeat:** the first note is F419's second note, already queued as f419-02. The two other notes are only here, so the cards aren't merged.
- **Gates list:** the list in `docs/workflow.md` ("Per-task loop", step 5) names every gate of `GATES` in `runner/gates.py`, in the same order, with more detail than the one in `docs/how-it-works.md`. Nothing is lost with the short list.
- **What guards the link:** `test_the_docs_link_real_files_and_the_readme_links_what_softfield_is` in `tests/runner/test_cli.py` already checks the relative links of every page in `docs/`. It checks the file, not the anchor.
- **The six readers don't fail alike:**

| Function | No file | Broken TOML | Not UTF-8 | Can't be opened |
|---|---|---|---|---|
| `project_name` | folder's name | folder's name | crashes | folder's name |
| `project_main` | `main` | `main` | `main` | `main` |
| `project_stacks` | none | `ConfigError` | `ConfigError` | `ConfigError` |
| `project_checks` | defaults | raw TOML error | raw error | raw `OSError` |
| `project_shots`, `project_run` | None | `ConfigError` | raw error | raw `OSError` |

- **Who catches these:** `ConfigError` is a `ValueError`, as the raw TOML error is. No caller of the six catches `TOMLDecodeError` by name: the places that do (`runner/cli.py`, `runner/notify.py`, `runner/setup.py`) read the machine's file.
- **Lines saved:** about 7 net in `runner/config.py`, not 20: the helper costs about 12, and the two functions that never fail keep their own `try`.
- **Left out:** `runner/setup.py` also reads `project.toml` itself in three places, and `runner/config.py` reads the machine's file in four. Neither is in the note.

## Decisions
- **D1.** `docs/workflow.md` keeps the list of gates, since it is the page of the rules; `docs/how-it-works.md` links it.
- **D2.** The helper, `_project_toml(repo)` in `runner/config.py`, returns the whole file as a dict, None when there is no file, and raises `ConfigError` naming the file for anything else. Ruled out: returning one table, as the note says: `project_stacks` tells a missing file from a missing key, and `[shots]` and `[run]` tell a missing table from an empty one.
- **D3.** The raw errors in the table above become `ConfigError`, and `project_name` falls back on the folder's name for a file that isn't UTF-8. Those are the only changes in behaviour.
- **Builds on** `ConfigError` and `PROJECT_TOML`. It makes the six copies of the read removable, and f421-02 removes them.

## Tickets
- f421-01-gates-listed-once (developer, refactor): D1
- f421-02-one-reader-of-project-toml (lead, refactor, as `runner/` is protected): D2, D3
