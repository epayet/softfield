---
id: f180-06-memory-page
milestone: f180-how-does-one-mould-their-taste
difficulty: 6
depends_on: [f180-04-memory-plate-on-the-review, f180-05-replan, f180-13-engineering-taste-for-every-job, f180-14-memory-plate-buttons-reach-the-runner]
agent: lead
commands: [rm .softfield/tasks/later/f127-02-who-reads-what.md]
files:
  - runner/memory.py
  - factory_dashboard/memory.py
  - factory_dashboard/app.py
  - factory_dashboard/templates/memory.html
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
  - tests/runner/test_memory.py
  - tests/factory_dashboard/test_memory.py
  - .softfield/tasks/later/f127-02-who-reads-what.md
tests:
  - tests/runner/test_memory.py
  - tests/factory_dashboard/test_memory.py
---

### Goal
A Memory page, last in More, shows every memory suggestion waiting for the owner, then each file a job is told, factory-wide and for the project the picker names, with who reads it, its last change, its word count and its text.

### Context
The picture to build is the Proposed of `.softfield/cards/f180-mockup/memory.html`, in the factory theme. Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D5, D7 and D8, and `.softfield/adr/59-the-factory-remembers-what-you-approve.md` item 5. Write the tests first.
- The files a job gets come from `brief` and `developer_instructions` in `runner/prompts.py`. List them once in `runner/memory.py`, from the same paths, and test that the two agree.
- The three parts are D7's, in its words. The machine folder comes from `config.author_override` in `runner/config.py`.
- The page follows `factory_dashboard/overview.py` (an `APIRouter` registered in `factory_dashboard/app.py`), with `picker_to="/memory"`. Factory-wide never changes with the picker; This project does.
- Waiting for you gathers D5's four sources and draws each with f180-04's plate: `memory_plate(suggestion, state, factory_project)` in `factory_dashboard/milestones.py`, which renders `factory_dashboard/templates/_partials/memory_line.html`. A suggestion's state is `memory.state(conn, suggestion)` (already in runner/memory.py), and one that is kept, dropped or refused is not waiting. Sources: a sheet's lines by `sheet_memories(sheet, key)` (source the card's short key); a planner reply's point with outcome `remember`, its `action` the line, parsed with `memory.suggestions(line, f"{thread}/m{message_id}")` as `_remember_plate` in `factory_dashboard/thread.py` does; `.softfield/reports/*.md` (source `report-<monday>`) and the backfill file under the factory's `.softfield/memory/` (f180-09 writes it; source `backfill`, absent until then) read with `memory.suggestions(text, source)`. `memory.waiting` and `memory.files` do not exist yet: add them in runner/memory.py. The factory's own repo is found as `_factory_project` in `factory_dashboard/milestones.py` finds it.
- The More list is `more_pages` in `factory_dashboard/templates/base.html`. The F281 width steps in `factory_dashboard/static/dashboard.css` show the pages by index (`data-i`), so give the eighth page its steps and check the F281 tests in `tests/factory_dashboard/test_app.py`.
- Remove `.softfield/tasks/later/f127-02-who-reads-what.md`: this page replaces it (D8).

### Done when
- `/memory?project=softfield` shows Waiting for you with a count, then Your preferences, Shipped with Softfield and This project (softfield's three files). Each file shows who reads it, its last change date, its word count and its text, folded except the first in each part
- Your preferences lists owner.md (working with you), engineering.md (your engineering taste, read by the developers too) and known-range.md. Each one missing from `~/.config/softfield/` shows the package's default, labelled "The author's, shipped as a default: your first Keep, or your own file put in its place, makes it yours". One that is there shows as yours
- engineering.md over 1,000 words shows its count in `--warn-ink`
- `?project=travel-companion` changes only This project's files
- a suggestion from a sheet, from a planner reply's `remember` point, from `.softfield/reports/` and from `.softfield/memory/backfill.md` each shows in Waiting for you; a kept or dropped one doesn't
- `owner.md` over 4,000 words, or a `project.md` over 2,000, shows its count in `--warn-ink`
- More lists Memory last, at every F281 width step, and nothing on a 390 px screen scrolls sideways
- `.softfield/tasks/later/f127-02-who-reads-what.md` is gone
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
