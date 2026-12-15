---
id: f388-01-backfill-tests-leave-project-md
milestone: f388-lead-suggestion-keeping-backfill-lines-on
difficulty: 2
depends_on: []
files:
  - tests/runner/test_memory.py
tests:
  - tests/runner/test_memory.py
tests_only: true
area: factory
---

## Goal
No test in `tests/runner/test_memory.py` reads `.softfield/project.md` from the repo, so keeping or dropping a line on the Memory page can never make main fail its tests.

## Context
- On 2026-12-10 at 10:18 the owner kept backfill lines from the Memory page. Each keep writes `.softfield/project.md` and commits it alone on main (`_remember` in `runner/requests.py`), without running tests: `runner/checks.py`'s `HOOK_SKIPS` lists `.softfield/project.md` as a file that can't break a check. Two tests read that file live and assumed no line was kept yet, so main failed its tests for two hours (fixed by commit 252da42a, which made them skip lines already kept).
- The tests, in the "the backfill" section of `tests/runner/test_memory.py`: `test_every_backfill_line_keeps_cleanly_and_all_kept_stay_within_budget` and `test_no_backfill_remember_repeats_a_line_the_files_hold`. Both read `BACKFILL_FILES`, whose `"softfield"` entry is the repo's `.softfield/project.md`, the one file there the owner's keeps write. The `"you"` and `"engineering"` entries are the package's default copies (`prompts.OWNER_DOC`, `prompts.ENGINEERING_DOC`), which a keep never writes (`memory.apply` writes the owner's own copy outside the repo), so reading those stays.
- A softfield-scope line that no longer applies is already refused at keep time with the file unchanged (`memory.apply` returns the reason), and the Memory page shows a file over its budget, so dropping the live check of project.md loses nothing the owner relies on.
- `test_every_quoted_line_of_the_backfill_is_a_suggestion_naming_its_sources` and `test_the_memory_page_waits_on_every_backfill_line` read only `.softfield/memory/backfill.md` (never written by a keep) and stay as they are.

## Done when
- `BACKFILL_FILES` no longer names the repo's `.softfield/project.md`; the two tests apply and compare only the `you` and `engineering` lines, and skip softfield-scope suggestions; the assertion that `"Product work is on hold"` is gone from the softfield text goes with it (it is about project.md). `test_every_quoted_line_…` still checks that the backfill has lines of all three scopes.
- The `_kept` skipping added by 252da42a stays only where it is still needed (the owner's own copies are outside the repo, so the package defaults never hold a kept line: if nothing needs it any more, it goes).
- Nothing in `tests/runner/test_memory.py` reads `memory.PROJECT_FILE` under the repo root.
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 603
gate_failures: []
tokens: 368017
```
