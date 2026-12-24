---
id: f324-06-coming-appears-and-leaves-by-itself
milestone: f324-the-planning-page-for-softfield-is
agent: developer
difficulty: 2
finding: checkpoint of f324-02, the desk's poll can't make Coming appear or disappear
depends_on: []
files:
  - factory_dashboard/templates/planning.html
  - tests/factory_dashboard/test_planning.py
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
On an open Planning page, Coming appears when something new arrives and disappears when its last item is gone, within one poll and without a reload.

### Context
Read `.softfield/cards/f324-the-planning-page-for-softfield-is.md` (D3).
- `factory_dashboard/templates/planning.html`: `#live-desk`'s `hx-select-oob` names `#desk-coming:innerHTML`. That section is drawn only when Coming has items. htmx swaps nothing when the element is missing from the page (nothing can appear) or from the answer (the last item stays, with its buttons). Its wrapper, `#live-desk-coming`, is always drawn: swap the wrapper instead.
- `tests/factory_dashboard/test_planning.py`: two browser tests that wait for the page's own 5 s poll (`wait_for_selector` with a timeout above 5 s; don't call `htmx.ajax` and don't send from the Plant box, which both redraw Coming by another road).
  - Open `/planning` with nothing in Coming, store a waiting plant with `_finished(..., result=None)`, wait for `#desk-coming`.
  - Open it with one waiting plant, finish that request as the runner would (`metrics.finish_request`, through `_write`), wait for `#desk-coming` to be detached.
- Three tests there assert the old attribute string (`Grep` for `#desk-coming:innerHTML`): change the string to the wrapper's. In `test_desk_coming_poll_wrapper_when_items_exist`, the last assertion (`"#live-desk-coming" in html`) passes whatever the wrapper does, since the page's script names it too: assert that the wrapper's own tag has no `hx-get`.

### Done when
- with the page open, a new waiting plant shows in Coming within one poll
- with the page open, Coming goes away within one poll once its last item is done
- the two new browser tests fail without the change
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1005
gate_failures: []
tokens: 1335944
```
