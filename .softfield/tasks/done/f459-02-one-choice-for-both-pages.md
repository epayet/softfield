---
id: f459-02-one-choice-for-both-pages
milestone: f459-let-me-tap-an-option-on
difficulty: 3
depends_on: []
refactor: true
files:
  - factory_dashboard/templates/_partials/choice_options.html
  - factory_dashboard/static/choice.js
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
The option buttons of a proposal's choice, and the script behind them, live in a partial and a static file that another page can use. The proposal's page behaves exactly as before.

### Context
- `factory_dashboard/templates/proposal.html`: the `choice-options` group in `#key-points` moves to `factory_dashboard/templates/_partials/choice_options.html`; the script block commented "F67 D4: a choice" moves to `factory_dashboard/static/choice.js`. `factory_dashboard/templates/_partials/deck_nav.html` is an example of a partial, `factory_dashboard/static/deck.js` of a page script.
- The script listens on the document (`click`, `input`, `comments-restored`) and finds the choice from the event's target, instead of binding each point once at load: the next ticket uses it on a page whose points are redrawn.
- In `factory_dashboard/static/dashboard.css`, the `.proposal-page .choice-option…` and `.choice-options` rules also apply under `.thread-page`, as `:is(.thread-page, .proposal-page)` does elsewhere in that file.
- **Load the new script before `factory_dashboard/static/deck.js`, which fires `comments-restored` as it loads: the choice must already be listening.**

### Done when
- `factory_dashboard/templates/proposal.html` holds no option button and no choice script of its own
- tapping another option, tapping the pick again, adding words, reloading with an answer kept in the tab, and an answer kept from an older draft all do what they do today
- an option's label with quotes or tags in it is still escaped
- a new test redraws `#key-points` in place (its HTML set again by the page) and taps an option: it is pressed and Send back shows
- the listed `tests:` pass, before and after the change (the new test only after)
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 5715
gate_failures: ['task-tests']
tokens: 5699027
```
