# ADR 61: A refactor keeps its tests, and a static site's content needs none

- **Status:** Accepted (by the owner, 2026-12-08)
- **Date:** 2026-12-08 (revised with F369's note the same day)
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 07](07-spend-less-frontier.md) item 4 (every ticket writes tests that fail on main's code) for two kinds of ticket, the way [ADR 53](53-copilots-checkpoint-is-final.md) and f8-09 did for `tests_only`. Changes the task format (`runner/instructions/task-format.md`), pre-flight (`runner/tasks.py`), the `task-tests` and `tests-fail-on-main` gates (`runner/gates.py`), `[checks]` in a project's `.softfield/project.toml` (`runner/config.py`) and the developer's rules 6 and 7 (`runner/instructions/rules.md`).
- **Evidence:**
  - F366 (owner, 2026-12-08), from the review of M34, Simpler: stampu/views.py (travel-companion). m34-01-busy-leaves-trip-notes moved one rule from `reply_turn` into `_busy`, keeping the page as it was, and added a test for a trip reply that loses the race, as its ticket asked. A move's test passes on main's code, so `tests-fail-on-main` failed Qwen twice and Sonnet once; Opus then landed the same work in 90 seconds: $0.96 and four hours. The review's M34-F1 kept the test: "no fix needed".
  - F369, merged into F366 (owner, 2026-12-08): "In refactor only tickets, the tests should not change actually, thus is a sign of trust that the code behaviour does not change. Also for static websites like video game guide, it may not need tests at all when it's simple."
  - video-game-guide's M1: five developer tickets, every one merged by Qwen on its first attempt, each writing a test file of its own (`tests/test_site.py`, `tests/test_fea_page.py`); what M1's review found (m1-cp5-1, fixed by m1-05b) no test had caught. `m1-01-fea-data`, a data file and its images, cost Opus $5.97, partly on `tests/test_fea_data.py`.
  - The "Simpler:" lines of [ADR 52](52-a-review-leaves-the-code-simpler.md) item 3 plant a refactor card on most reviews, so m34-01's shape will keep coming.

## Decisions (⚑ = deviates from an earlier decision)

### A refactor
1. **A ticket may say `refactor: true`.** It marks a change to how the code is written, not to what it does: a move, a rename, a split, a merge, a helper reused. The planner or the lead marks it when writing the ticket; a developer can't.
2. **⚑ Its existing tests keep their assertions** (F369). A refactor changes a test only where the move forces it: an import, a name, a patched path. Its ticket may still ask for a new test that pins a case nothing covers before the move (m34-01's lost race), which passes on main as it should. The review reads the diff in `tests/` for an assertion that changed.
3. **⚑ `tests-fail-on-main` passes a refactor ticket,** saying "a refactor: its tests pass on main's code, as they should". Every other gate still runs: the ticket's own tests and every test file on main must pass on the branch.
4. **Pre-flight: a refactor ticket names at least one `tests:` file that exists on main**, so something already guards the behaviour it keeps; without one it goes to the lead. A refactor of tests alone stays a `tests_only` ticket.
5. **Its Done when says so:** "the listed `tests:` pass, before and after the change" in place of "and fail without the change". A card that refactors and changes behaviour writes two tickets, the refactor first.

### A static site's content
6. **⚑ A project may list its content paths:** `content = [...]` in `[checks]` of its `.softfield/project.toml`, globs of files that hold no logic (data, text, styles, images): for video-game-guide, `site/**/*.json`, `site/**/*.css`, `site/**/img/**`. None by default: every project keeps today's rule until its lead adds the line.
7. **⚑ A ticket whose `files:` are all content paths may have `tests: []`.** Pre-flight refuses an empty `tests:` when any of `files:` isn't one. The `task-tests` gate then passes it, unless the branch changed a file outside the content paths (beside `ALWAYS_ALLOWED`): that fails, as a `tests_only` ticket's code change does.
8. **Logic keeps its tests, however simple the site.** A script (`guide.js`) or a page built by code is not content: its tickets write tests as today. The all-tests gate, the checkpoint, the review and, where the project has `[shots]`, its pictures still read every content change.

### Both
9. **Rule 6 for developers** gains: "On a `refactor: true` ticket, they pass before your change and after it; on a ticket with no `tests:`, you write none." Rule 7 gains: "On a refactor, change a test's imports or names only, never what it asserts."

## What doesn't change
- Every other ticket's tests must still fail on main's code.
- `tests_only` keeps its meaning (a weak test strengthened, nothing outside `tests/` changed) and its own skip.
- Lead tickets and escalations run `check-all`, which never ran these gates.

## Alternatives turned down
- **A refactor changes no test at all** (F369 as written): the gate already passes a ticket that changes no test file, but a move must update a test's imports, and M34's review kept the new pinning test. Item 2 keeps the trust (no assertion changes) without refusing either.
- **A refactor's tests must pass on main** (an inverted gate): a move breaks main's imports and patched names, so honest refactors would fail with an `ImportError`, the waste this ADR removes.
- **A whole project with no tests** (`tests = false`): video-game-guide's `guide.js` picks classes and hints at teams, real logic that Qwen tested for free. Content paths drop the tests that check nothing and keep those that do.
- **Telling content apart by suffix** (`.css`, `.json`, `.html`): in a Django project a `.html` file is a template with logic; only the project knows which of its files are content.
- **Reuse `tests_only`:** it forbids any change outside `tests/`, and both kinds here change code or content.

## Consequences
- **Saved:** each refactor ticket that pins a case stops costing three failed attempts and an Opus escalation (about $1 and hours, m34-01). Content tickets stop writing tests of a JSON file or a stylesheet; on a lead ticket like m1-01 that is real Opus time.
- **Risk:** a ticket wrongly marked a refactor, or a content path that hides logic, loses one gate. The planner marks the first and the lead writes the second; every test on main still runs; the review reads the diff.
- **Builds on** the `tests_only` field and skip, and the `[checks]` table (`Checks`, `project_checks`). It adds one ticket field and one project setting, and removes nothing.
