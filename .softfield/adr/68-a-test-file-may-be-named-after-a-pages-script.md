# ADR 68: A test file may be named after a page's script, style sheet or template, not only a Python module

- **Status:** Accepted (by the owner, 2026-12-26)
- **Date:** 2026-12-26
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** ADR 00 A1 and ADR 06's "one test file per module", as the `layout` check holds it (`layout_problems` in `runner/gates.py`), and `AGENTS.md` item 5. [ADR 55](55-a-file-at-its-size-limit-is-split-by-plan.md) doesn't change: its limits, its list and its ban on `_2` or `_part` files stand.
- **Evidence:**
  - Six test files are over ADR 55's 4,000 lines. F445 plans to bring one under (`tests/runner/test_requests.py`). For four of the other five, F446's plan finds modules their tests already belong to, or a part of the code that makes a module of its own.
  - The fifth, `tests/factory_dashboard/test_app.py`, has 6,163 lines for a module of 523. By their subjects, about 4,000 of them test no Python: the top bar and its menus (`factory_dashboard/templates/base.html`), the notifications (`factory_dashboard/static/notify.js`), the colours and panels (`factory_dashboard/static/dashboard.css`). They sit there because the check accepts no other name.
  - The check already matches a folder of browser tests to JavaScript modules, for another project. It takes one kind of file per test folder.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **A page's script, style sheet or template counts as a module.** Its tests go in a file named after it: `notify.js` → `test_notify.py`, `dashboard.css` → `test_dashboard.py`, `base.html` → `test_base.py`. Still one test file per name: `board.py`, `board.js` and `board.html` share `test_board.py`.
2. **A project says which files count.** In `[checks.layouts]`, a test folder takes one `[folder, suffix]` pair, as today, or a list of pairs. Softfield lists four for the dashboard: its modules, scripts, style sheets and templates. A project that changes nothing keeps today's rule.
3. **When to use it:** a test whose subject is a script, a style sheet or the frame every page shares goes to that file's tests. A test of one page's route or data stays with the page's module.

## Alternatives turned down
- **Files by topic (`test_app_notifications.py`), listed in the settings:** it fits any module, so it is the easy way out each time a file grows, and the reason to split the code goes away. Nothing in the name says which code is tested.
- **A folder per module (`tests/runner/test_loop/`):** the same, and every import between test files changes.
- **A higher limit for tests:** `tests/runner/test_loop.py` would need three times today's.
- **A Python module made for each group of tests:** code moved only to please the check.

## Consequences
- A small change to one check and one setting; no new check, table or page.
- **Risk:** a developer has more names to choose from, so a test may land in the wrong one of two files. The review sees it, and nothing breaks.
- If a module's own tests ever pass the limit with nothing left to split, this doesn't help: that comes back as its own question.
