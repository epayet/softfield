---
id: f459-03-tap-an-answer-on-the-thread
milestone: f459-let-me-tap-an-option-on
agent: lead
difficulty: 4
depends_on: [f459-01-options-on-a-question, f459-02-one-choice-for-both-pages]
files:
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/_partials/choice_options.html
  - factory_dashboard/static/choice.js
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
On a card's thread, the owner answers a question by tapping one of its options, then Send.

### Context
Build the Proposed picture of `.softfield/cards/f459-mockup/question-options.html`, with "Nothing pressed" chosen. Read D3, D4 and D5 in `.softfield/cards/f459-let-me-tap-an-option-on.md`.
- `factory_dashboard/templates/thread.html`: the macro `draw` draws each point; `#reply` sends every `textarea.comment` by point number; the script under it writes `#progress`.
- A thread's choice differs from a proposal's in two ways: nothing is pressed at first, and the pick is an answer like any other. The words box is the point's Comment… fold, always there. As on a proposal, the page sends a hidden `textarea.comment`, made from the option and the words, so the point has only one.
- `factory_dashboard/static/deck.js` keeps and restores `textarea.comment`; the conversation is redrawn in place after a send and when the lead answers.
- A point has options only when the lead gave them: every stored reply so far has none.

### Done when
- on the lead's latest reply, a question with options shows "Your choice", the options with "Lead's pick" on the lead's, none pressed, and Comment… under them
- tapping an option presses it alone, the lead's pick too; tapping it again takes the answer back
- Send with only a tapped option posts one `plan_message` whose comment on that point is "Chose: <label>"; with words added they follow on the next line; words alone are the comment as typed
- the sent message shows "On N: Chose: …" at once, and Edit on it keeps the answer
- a tapped option and its words come back after a reload; a redraw of the conversation under the same reply keeps them
- the line over the reply box reads "4 points · 0 of 1 answered · 0 comments" when the reply has a question with options, and counts as today when it has none; the words beside Send add "A question you leave follows the lead's pick." only in the first case
- on an older reply, and while a reply is on its way, the options show switched off, with no Comment…
- a point without options looks and works as today
- the options are at least 44 px tall and the page passes the layout check at 390 px, where the deck marks the point's dot once it is answered
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
