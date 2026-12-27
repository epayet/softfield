---
id: f440-11-archived-latest-twenty
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: [f428-01-archived-lists-built-once, f440-10-desk-says-it-once]
files:
  - factory_dashboard/planning_page.py
  - factory_dashboard/templates/planning.html
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
The Planning page lists the 20 latest archived threads, with a link to all of them.

### Context
The picture to build is the open Archived fold in Proposed under "/planning" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D3 and D6 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `def archived_lists` in `factory_dashboard/planning_page.py` is the one function that returns the archived threads, latest first, and those set aside. The page shows the first 20 of the first list; the function still returns them all.
- The desk's 5-second refresh in `factory_dashboard/templates/planning.html` fetches this whole page, so all the archived rows travel each time today. Its address doesn't change.

### Done when
- with 21 archived threads the fold's heading says "Archived · 21", 20 rows show, the latest first, and a line says "the 20 latest show" with a link "all 21 ›"
- the link opens the Planning page with `archived=all`, the same project, the fold open and every row in it
- with 20 or fewer there is no such line
- Set aside still lists every one of its threads
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
