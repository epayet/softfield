---
id: f180-20-ask-the-lead-about-a-suggestion
milestone: f180-how-does-one-mould-their-taste
difficulty: 4
depends_on: [f180-19-edit-before-you-keep]
files:
  - factory_dashboard/templates/_partials/memory_line.html
  - factory_dashboard/milestones.py
  - factory_dashboard/static/idea.js
  - tests/factory_dashboard/test_memory.py
tests:
  - tests/factory_dashboard/test_memory.py
---

### Goal
Every waiting memory plate has "Ask the lead". The owner writes a question, and it goes as a planning message to the suggestion's thread, quoting the line. The plate then says "Asked the lead", with the owner's first words and a link to that thread, and keeps its other buttons.

### Context
The picture is the first plate in the Proposed of `.softfield/cards/f180-mockup/suggestion-actions.html`. Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D16.
- A thread's message is a `plan_message` request: subject the thread, value `{text, comments}`. The thread's own send is in `factory_dashboard/templates/thread.html` (its `hx-vals`). Send `comments` as `{}`, and add `about`: the suggestion's id.
- The thread: a suggestion whose `source` is a card's short key (a review's) goes to that card. One from a reply (`<thread>/m<n>`) goes to that thread. The backfill's and a report's go to `general`. `source_words` in `runner/memory.py` shows the source forms.
- The text starts with the line as the source wrote it (`> Remember (softfield): …`), then a blank line, then the owner's words.
- "Asked" comes from the newest `plan_message` request whose value's `about` is the plate's id. Read it in `memory_plate` in `factory_dashboard/milestones.py`, beside its state. Build the box like f180-19's Edit box, in `factory_dashboard/static/idea.js`.
- Check with a runner test that a `plan_message` with an extra `about` key is applied like any message (`_plan_message` in `runner/requests.py`). If it's refused, stop and write BLOCKED.md: `runner/` is protected.

### Done when
- a waiting plate shows Ask the lead; sending posts `plan_message` to the right thread for a review's, a reply's and the backfill's suggestion, with the quoted line first and `about` set
- after sending, the plate shows "Asked the lead · <first words> · <thread> ›" with a link to `/planning/<thread>`, and its other buttons stay
- an empty question sends nothing
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 279
gate_failures: ['protected-paths', 'protected-paths']
tokens: 3895
```
