---
id: f359-05-one-waiting-plant-row
milestone: f359-i-can-only-edit-ideas-i
difficulty: 4
depends_on: []
files:
- factory_dashboard/templates/planning.html
- factory_dashboard/coming.py
- tests/factory_dashboard/test_coming.py
tests:
- tests/factory_dashboard/test_coming.py
finding: f359-i-can-only-edit-ideas-i-F1
---

### Goal
Draw a waiting plant in Coming seeds with one `<details>` row, whether or not an edit is on its way, closed until the owner taps it.

### Context
- `factory_dashboard/templates/planning.html`, the `#desk-coming` loop: f359-01 copied the whole F14 editor (form, Save, Cancel it) into a second `<details>` for a plant with an edit on its way. Keep one `<details class="waiting-plant">` and add, only when an edit is on its way, the `on-its-way-plant` class, the "Tap to edit again" tag (`.again`) and the request status partial.
- That second row carries `open`: the live refresh (`#live-desk-coming`, every 5 s) draws it open again each time, so the owner can't fold it, and "Tap to edit again" sits over an open box. Drop `open`; after Save the row is drawn folded, showing the edit on its way.
- The template tells a too-late row by comparing `item.words` with a copy of the sentence in `coming` (`factory_dashboard/coming.py`). Give `WaitingPlant` a `late: bool = False` field, set it where the too-late row is built, and test `item.cancelled or item.late` in the template.
- `tests/factory_dashboard/test_coming.py`: f359-01 loosened `test_save_posts_a_change_and_the_row_shows_it_at_once` and `test_save_on_an_older_plant_posts_its_title_and_thoughts` from exact `_coming_lines(page) == [...]` lists to `in` checks. Put the exact lists back, with the folded row's lines.

### Done when
- a plant with an edit on its way is drawn folded, dashed orange, with its new title, "changed · planting at the runner's next pick", "Tap to edit again" and the request's status; tapping it opens the box holding the latest words, with Save and Cancel it
- in the browser test, after the first Save the owner opens the row again, saves a second text, and `_asked_changes` holds both changes in order; the row then shows the second text
- a cancelled plant and a too-late change still show as a closed row with no buttons, as before
- `planning.html` holds the plant editor's form once
- the two browser tests above assert the exact list of Coming's lines again
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: stopped)
attempts: 3
tokens: 6774160
logs: .softfield/var/runs/20261208-145448/f359-05-one-waiting-plant-row
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
