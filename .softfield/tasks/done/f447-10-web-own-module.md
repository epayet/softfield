---
id: f447-10-web-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 2500                      # a move counts its lines twice: removed and added
depends_on: [f447-09-plates-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/app.py
  - factory_dashboard/web.py
  - factory_dashboard/queries.py
  - factory_dashboard/reports.py
  - factory_dashboard/plates.py
  - factory_dashboard/coming.py
  - factory_dashboard/planning.py
  - factory_dashboard/overview.py
  - factory_dashboard/requests.py
  - tests/factory_dashboard/conftest.py
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_web.py
  - tests/factory_dashboard/test_queries.py
---

### Goal
What every page needs of the web (the database, the clock and the project of a request, the templates and their filters) lives in `factory_dashboard/web.py`, below every page, with its tests in `tests/factory_dashboard/test_web.py`; every page serves the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8), and follow f447-09's commit.
- To move from `factory_dashboard/app.py`: `HERE`, `templates` with its filters and globals, `_AGENT_TOKENS`, `_static_cache`, `def agent_token`, `def shown`, `def when`, `def static`, `def get_db`, `def writable`, `def get_project`, `def get_now`, and `Db`, `Project` and `Now`.
- To `factory_dashboard/queries.py`: `def usd`, `def pct` and `def ago`, which need no web; the new module registers them as filters.
- What stays: `def create_app`, `def serve`, `def from_env`, `def code_version` and the version's poller, `HOST` and `PORT`, and for now the status, `def top_bar` and `def render`.
- `templates.env.filters.update(md=inline_html)` in `create_app` joins the other filters.
- Every module of `factory_dashboard/` that imports one of these from `factory_dashboard/app.py` imports it from its new home; `render` still comes from the app.
- Trap: `app.dependency_overrides` is keyed by the function (`get_now`, `get_db`), so the tests' overrides must name the new module's. D6 for the rest: `tests/factory_dashboard/conftest.py` first.
- No import inside a function goes here: the next four tickets need this one. Then D8, `.softfield/developer.md` included (`_clock` stays).

### Done when
- `factory_dashboard/web.py` imports only `factory_dashboard/queries.py`, `factory_dashboard/markup.py` and `runner/usage.py` of ours
- no module imports `Db`, `Now`, `Project`, `templates`, `usd`, `pct` or `ago` from `factory_dashboard/app.py`
- the tests that call the moved functions are in the test files of their new modules, none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
