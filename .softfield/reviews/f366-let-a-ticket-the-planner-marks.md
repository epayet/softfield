# Review: F366, A ticket marked as a refactor skips the "tests fail on main" check

- **Status:** done, signed off by the owner on 2026-12-15.

**Status:** round 1 done, ready for your sign-off: the review fixed its one should-fix finding itself.

### 1. What changed
- A ticket the planner marks `refactor: true` no longer fails because its tests pass on main's code. A move like m34-01 can now merge on its first attempt instead of failing three times and escalating to Opus.
- A refactor ticket has to name at least one test that already exists on main, so something still guards the behaviour it keeps. Without one, it goes to the lead.
- A project can list its content paths (`content = [...]` under `[checks]`). A ticket that only changes those files (data, styles, images) can say `tests: []` and writes no test. If the branch changes any other file, the check fails and names it.
- The developer's rules, the ticket format, the ticket-writing guide and the workflow doc now describe both kinds of ticket.

### 2. How to test it yourself
1. On the next "Simpler:" card that comes out as a refactor, open its ticket on the dashboard: it should say `refactor: true` and name an existing test file.
2. When it runs, its gates on the run's page should show `tests-fail-on-main` passed with "a refactor: its tests pass on main's code, as they should", with no escalation.
3. Once video-game-guide's lead adds its `content` line (D6), a data-only ticket there should show `task-tests` passed with "a content ticket: no tests to run".

### 3. Done when, as of now
- **Met:** `refactor: true` is read from a ticket's frontmatter, and anything other than true or false fails to parse (tests).
- **Met:** `tests-fail-on-main` passes a refactor ticket and says why. A ticket without the field is still checked as before (tests for both).
- **Met:** pre-flight refuses a refactor ticket when none of its `tests:` files exist on main (test).
- **Met:** `content = [...]` in `[checks]` is read, and is empty by default (test).
- **Met:** `tests: []` parses. Pre-flight refuses it unless every `files:` path matches a content glob, and also when the project has no `content` line (tests).
- **Met:** `task-tests` passes a no-tests ticket that changed only content paths (plus `.softfield/discoveries.md`) and fails one that changed anything else, naming that file (tests).
- **Met:** task-format, task-writing, rules.md items 6–7 and docs/workflow.md describe both kinds of ticket. The review also brought developer.md note 1 in line with them.
- **Your check:** no real refactor or content ticket has run yet: the live database has neither case, so this rests on the tests until steps 2–3 happen.

### 5. Decisions made along the way
- **A missing `tests:` key still fails to parse; only an explicit `tests: []` is allowed.** That way a ticket that forgets the key can't pass as a content ticket by accident. The other option was to let a missing key mean "no tests". *Lead, f366-02-content-needs-no-tests.*
- **Developer note 1 now makes an exception for refactors.** That note said "a new test that passes before your change means write BLOCKED.md", which would have sent Qwen to the lead on every refactor that pins a case. *The review.*

### 6. What next
- **Factory:**
  > When the review reads a `refactor: true` ticket's diff, flag any changed `assert` line in an existing test file automatically, so ADR 61's "assertions untouched" rule is checked rather than trusted.
  > Show a small "refactor" or "content" tag on a ticket's crate and in its gate list on the dashboard, so I can see at a glance why it skipped a check.

### 8. How the work went
- Both tickets were lead tickets, and each passed on its first attempt in about six minutes. The gap was a rule the plan didn't list: the developer's notes contradicted the new ticket kind. When a gate is relaxed, the review should search every instruction file for the old rule, not only the files the card names.
  > Remember (engineering): When you relax a rule, grep every instruction and note for the old wording, not only the files the plan lists.

<!-- runner report -->
<!-- /runner report -->
