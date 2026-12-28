---
id: f440-15-bench-off-the-menu
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
agent: lead
depends_on: [f440-05-agents-numbers]
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/templates/agents.html
  - factory_dashboard/bench.py
  - factory_dashboard/templates/bench.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_base.py
  - tests/factory_dashboard/test_bench.py
  - tests/factory_dashboard/test_memory.py
---

### Goal
Bench leaves the menu and is reached from the Agents page, and the logo no longer carries the machine's address.

### Context
The picture to build is the top bar in Proposed under "/queue, /history, /memory and the top bar" in `.softfield/cards/f440-mockup/say-it-once.html`.
- `more_pages` in `factory_dashboard/templates/base.html` is the menu. `factory_dashboard/static/dashboard.css` gives each page its width and its step by its place (`data-i`): with nine pages, Tickets takes place 9, with its own width, and the last step has one page less.
- `/bench` stays, with Agents lit in the menu.
- `SUB_MENU` in `tests/factory_dashboard/test_app.py` lists the menu's pages, `tests/factory_dashboard/test_base.py` measures the menu at several widths; `tests/factory_dashboard/test_memory.py` reads the numbered links of the panel.

### Done when
- the menu has nine pages after Board, in today's order without Bench, in the row and in the sub menu
- at every width the tests measure today, nothing in the menu overlaps or moves between pages, and all nine show without the sub menu where the ten do now
- the Agents page links to "Bench: finished tickets replayed" at its foot, only when the project has a bench; `/bench` still opens, lights Agents, and has a way back to it
- an empty Bench page says so without a terminal command, and `COMMAND` is gone from `factory_dashboard/bench.py`
- the logo has no address under it at any width, and its style rule is gone
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
