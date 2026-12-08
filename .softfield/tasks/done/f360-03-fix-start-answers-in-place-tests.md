---
id: f360-03-fix-start-answers-in-place-tests
milestone: f360-i-created-a-new-project-and
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_projects.py
tests:
- tests/factory_dashboard/test_projects.py
finding: f360-i-created-a-new-project-and-P3459-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f360-01-start-answers-in-place's tests: The new tests check markup presence but not the done/refused behavior

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f360-01-start-answers-in-place.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f360-i-created-a-new-project-and-P3459-2, blocking: in `tests/factory_dashboard/test_projects.py`, line 493.

### Finding
f360-i-created-a-new-project-and-P3459-2: The new tests check markup presence but not the done/refused behavior
> test_the_projects_page_has_a_start_slip_template_and_its_parts only finds the template and individual classes and merely finds id=start-sent anywhere; it does not assert #start-sent is inside the drawn slip or assert the request poll is contained by it. test_start_it_sends_the_forms_json_and_shows_the_plate_at_once checks the dashed plate and request text but never exercises a done or refused result. The test suite must assert on done: Started · name, step 2, first-card link, real plate without dashed plate, reset/enabled form; on refusal: Not started, runner words, fail edge, words retained and form enabled; and a held unsent order suppresses redraw.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 801
gate_failures: []
tokens: 563497
```
