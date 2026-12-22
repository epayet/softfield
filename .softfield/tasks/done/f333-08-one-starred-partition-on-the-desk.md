---
id: f333-08-one-starred-partition-on-the-desk
milestone: f333-i-would-like-to-star-or
difficulty: 3
depends_on: []
files:
  - factory_dashboard/planning.py
  - factory_dashboard/coming.py
tests:
  - tests/factory_dashboard/test_planning.py
finding: f333-i-would-like-to-star-or-F2
area: factory
refactor: true
---

## Goal
The desk splits To sign off and Your answers wanted into starred and the rest in one place, instead of building the same split three times per group.

## Context
- `factory_dashboard/planning.py`, `def desk`: each of the two groups filters its items four times (`items` as starred plus rest, then `starred_items`, then `rest_items`), and `_with_starred` is also run on the seeds, which never show a star.
- `factory_dashboard/coming.py`, `class DeskGroup`: `starred_items` and `rest_items` are stored fields beside `items`; the template (`factory_dashboard/templates/planning.html`) reads only `items` and whether `starred_items` is empty, and only tests read `rest_items`.

## Done when
- `DeskGroup.starred_items` and `DeskGroup.rest_items` are read-only properties worked out from `items` (`starred is True`, and the others, each in `items`' order); they are no longer constructor fields.
- `desk` orders each of the two groups' items once (starred first, each part in today's order) with one small helper, and no longer runs `_with_starred` on the seeds: a seed's `starred` stays None, as `_with_starred`'s docstring says.
- The desk reads exactly as before: same groups, same order, same "★ Starred" and "The rest" rules.
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 640
gate_failures: []
tokens: 495361
```
