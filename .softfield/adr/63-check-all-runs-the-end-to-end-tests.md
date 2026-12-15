# ADR 63: check-all runs a project's end-to-end tests, so every merge does

- **Status:** Accepted (by the owner, 2026-12-15)
- **Date:** 2026-12-15
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** the per-task gates and the review's trigger in `docs/workflow.md` ("Per-task loop" step 5, "Milestone review loop"): end-to-end tests ran at the review only ("e2e runs on staging, not here", `runner/gates.py` `is_test_file`). Changes `runner/checks.py` `check_all`, and so every gate that calls it.
- **Evidence:**
  - F393 (owner, 2026-12-14): "Run a project's end-to-end tests before a lead ticket merges (or in check-all when they're quick), so a ticket that breaks one is caught on its own branch instead of stopping the milestone's review later."
  - video-game-guide's M11 review stopped at its first round on 2026-12-14 19:51 ("end-to-end tests fail on staging", desk item 713) and waited three and a half hours for the owner. Its ten merges were four lead tickets, an escalation's finish and five developer passes: the review can't say which one broke the test, and no one could see it before all ten were on main.
  - The same stop on video-game-guide's M1 (item 652, 2026-12-08, six and a half hours) and four on Softfield in October (items 117, 118, 120, 166).
  - Cost: video-game-guide's whole run that ended in item 713 (pick, e2e run, stop) took 75 seconds, so its suite takes about a minute. Softfield and Travel companion name no end-to-end folders and pay nothing.
  - ADR 61 items 6–7 let video-game-guide's content tickets (data, styles, images) merge with no tests of their own: its end-to-end tests are the only check that reads the page those files make.

## Decisions (⚑ = deviates from an earlier decision)
1. **⚑ `check-all` gains an `e2e` check, last,** that runs the project's end-to-end tests: the folders in `[checks] e2e` with the project's own command (F373's `e2e_command`). One function runs them, for check-all and for the review alike. With no folders named it passes and says "none", as the review's run does today.
2. **⚑ So every merge runs them, not only a lead ticket's** (the owner's note named lead tickets): a developer's pass, an escalation's `finish` and a lead ticket all merge only when `check-all` passes. Of M11's ten merges, six weren't lead tickets.
3. **A red main holds, it doesn't block** (F106 D5): `e2e` is a check like `tests`, so when main fails it too, a lead ticket waits for main with its work kept, and the owner gets one `main-red` item, as for any other check.
4. **No speed switch yet.** The only suite in the factory takes about a minute; a developer attempt takes 10 to 60. A `[checks]` switch to leave `e2e` out of check-all waits for a project whose suite is slow (low ceremony).
5. **The review keeps its own run** before round 1: it is the last net for commits outside the runner (the owner's, a checkpoint's), costs a minute, and its stop now means "something outside a ticket broke it".

## What doesn't change
- Where the tests live (`[checks] e2e`), how they run (F373's `e2e_command`) and the `test-patterns` gate on `tests/e2e/`.
- A project with no end-to-end folders: Softfield and Travel companion run exactly as before.
- `tests-fail-on-main` and the ticket's own `tests:`: an end-to-end test is still not a ticket's test file.

## Alternatives turned down
- **Lead tickets only** (the note as written): leaves out six of M11's ten merges, the developers' among them, which are the likeliest to break a page.
- **Only at the runner's merge, not in the developer's own `check-all`:** the developer would pass its own check and then fail the merge on a check it never ran, an attempt spent learning what the command could have told it.
- **Run them only when the diff touches the app's pages:** every file can break a page (ADR 61's content files most of all); guessing which ones do saves a minute and loses the point.

## Consequences
- **Caught where it's made:** a ticket that breaks an end-to-end test fails on its own branch, with its own author and attempts, instead of stopping the review for hours with ten suspects.
- **Cost:** about a minute more per `check-all` on video-game-guide (and Coucou, once it has a milestone); none elsewhere.
- **Risk:** a flaky browser test now costs a developer attempt or blocks a lead ticket, where before it cost one review stop. Item 3 turns a test that fails on main too into a `main-red` item, not a run of blocked tickets.
- **Builds on** `check_all`, `run_e2e` and `[checks] e2e` (with F373's `e2e_command`). It adds one check and removes nothing: the review's run stays (item 5).
