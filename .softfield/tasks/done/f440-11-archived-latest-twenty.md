---
id: f440-11-archived-latest-twenty
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: [f428-01-archived-lists-built-once, f440-10-desk-says-it-once]
files:
  - factory_dashboard/planning_page.py
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
The Planning page lists the 20 latest archived threads, with a link to all of them.

### Context
The picture to build is the open Archived fold in Proposed under "/planning" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D3 and D6 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `def archived_lists` in `factory_dashboard/planning_page.py` is the one function that returns the archived threads, latest first, and those set aside. The page shows the first 20 of the first list; the function still returns them all.
- The desk's 5-second refresh in `factory_dashboard/templates/planning.html` fetches this whole page, so all the archived rows travel each time today. Its address doesn't change.
- The picture's archived rows are one line on a wide screen. f440-10's rule for that, "F440 D4" in `factory_dashboard/static/dashboard.css`, starts with `#desk`, and `#archived` and `#set-aside` are outside it, so their rows are still two lines. `test_a_desk_row_with_only_a_title_and_words_is_one_line_when_wide` in `tests/factory_dashboard/test_planning.py` measures the desk's rows in a browser.

### Done when
- with 21 archived threads the fold's heading says "Archived · 21", 20 rows show, the latest first, and a line says "the 20 latest show" with a link "all 21 ›"
- the link opens the Planning page with `archived=all`, the same project, the fold open and every row in it
- with 20 or fewer there is no such line
- Set aside still lists every one of its threads
- from 700 px wide, an Archived or Set aside row has its title and its words on one line, the words on the right; on a phone they stay on two lines
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 3062
gate_failures: ['stopped']
tokens: 5891495
```
