# F393 review: Every merge runs the project's end-to-end tests, not only the review

- **Status:** done, signed off by the owner on 2026-12-19.

**Status:** review round 1 done. One blocking finding (a developer's pass still merged without the end-to-end tests) and one nit, both fixed by the review. Ready for sign-off.

### 1. What changed
- A project's end-to-end tests now run before every merge, whoever did the work: a developer's pass (a gate, `e2e`, after the other tests), a lead ticket and an escalation's finish (`check-all`'s last check). A ticket that breaks a page fails on its own branch instead of stopping the milestone's review hours later.
- When main itself fails those tests, the ticket waits on its branch and you get one "main fails e2e" item, as for the other tests. A developer's attempt that fails only there costs no attempt.
- Softfield, Coucou and Travel companion name no end-to-end folders: nothing runs and nothing changes for them. The review still runs the tests once before round 1, as a last check.

### 2. How to test it yourself
1. Un-archive video-game-guide (its `project.toml` names `tests/e2e`) and give it a small developer ticket. On the run's page, the ticket's gates show an `e2e` line after `all-tests`, taking about a minute.
2. Give it a lead ticket too: its `check-all` log ends with an `e2e` check.
3. On Softfield, open any run page after the next merge: `e2e` shows as passed in seconds ("no end-to-end tests in [checks]").
4. At video-game-guide's next milestone review, the end-to-end stop should not appear unless something outside a ticket broke the tests.

### 3. Done when, as of now
- **Met:** `check-all` ends with an `e2e` check that runs the review's own function. With no folders named, it passes and runs nothing. A failing run fails it with the run's output, and `only=["e2e"]` runs it alone.
- **Met:** `checks.py`, `milestone.py` and, since the review, the developer gates call one function (`run_e2e`, now in `runner/gates.py`), with no import cycle. The tests that patch the review's run still pass.
- **Met:** `docs/workflow.md` names the `e2e` check in the gate list and says in the review's trigger that the tests already ran at every merge. `is_test_file`'s docstring no longer mentions staging.
- **Met:** the tests pass (4,881 runner and dashboard tests after the review's fixes) and fail without the change. ruff and mypy are clean.
- **Your check:** a video-game-guide merge shows the `e2e` gate on its run page.

### 5. Decisions made along the way
- **`run_e2e` moved from `runner/loop.py` to `runner/gates.py`.** It sits beside `GateResult`, so `checks.py` can import it without importing the loop. The card left the place to the ticket. *The lead, on f393-01.*
- **The end-to-end tests are also a developer gate, not only a `check-all` check.** A developer's pass merges on the gates, never on `check-all`, so D1 alone missed the merges ADR 63 aims at most. The gate calls the same function. *The review.*
- **A developer attempt that fails `e2e` where main fails too waits on its branch and costs no attempt,** as `all-tests` already did (ADR 63 item 3 named only lead tickets). *The review.*

### 6. What next
- **Factory:**
  > The review's stop text "end-to-end tests fail on staging" in runner/milestone.py (E2E_STOP) should drop "on staging": the factory has no staging, and since ADR 63 the stop means something outside a ticket broke them on main.
  > Add a test that every check in check-all has a matching developer gate or is listed as left out on purpose, so a check meant for every merge can't miss the developers' merges again.
  > The run page should show how long the e2e gate takes per merge on each project, so I can see when a suite gets slow enough to need ADR 63's switch to leave it out.

### 8. How the work went
- One lead ticket, merged on its first attempt in about 7 minutes. It built the plan exactly, but the plan and ADR 63 both assumed every merge waits on `check-all`. A developer's pass merges on the per-task gates, so the change missed the merges it was mainly for. The review fixed it and added the tests. The check-parity plant above would have caught it.
  > Remember (softfield): a developer's pass merges on the task gates, not on check-all, so a rule for "every merge" goes in both (runner/gates.py GATES and runner/checks.py check_all).

<!-- runner report -->
<!-- /runner report -->
