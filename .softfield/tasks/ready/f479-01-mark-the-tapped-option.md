---
id: f479-01-mark-the-tapped-option
milestone: f479-on-an-older-reply-in-a
agent: developer
difficulty: 3
depends_on: []
files:
  - factory_dashboard/thread_messages.py
  - factory_dashboard/thread.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/_partials/choice_options.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_thread_messages.py
  - tests/factory_dashboard/test_thread.py
---

### Goal
On a card's thread, a question whose options can't be tapped any more marks the option the owner tapped.

### Context
Build the Proposed picture of `.softfield/cards/f479-mockup/your-answer.html`. Read D1 to D4 in `.softfield/cards/f479-on-an-older-reply-in-a.md`.
- `factory_dashboard/thread_messages.py` has `Message`: a lead message's `points` are the lead's, an owner message's are `{"n": 4, "comment": "Chose: <label>"}`, with the words the owner added on the next line. Add one function there that takes the messages, oldest first, and returns them in the same order and number, with the chosen option on the lead's point. `factory_dashboard/thread.py` pairs messages with database rows by position.
- **Call it in `thread_page` after the waiting `plan_message` requests are added and before the waiting `send_back` ones.** A send-back's comments are numbered by a proposal's key points, not by the reply's points, so they must never mark a question.
- `factory_dashboard/templates/thread.html`, macro `draw`: `live` says whether the options can be tapped. It includes `factory_dashboard/templates/_partials/choice_options.html`, which `factory_dashboard/templates/proposal.html` includes too.
- The chosen option may be the first one: index 0 is an answer, not "none".
- `factory_dashboard/static/choice.js` needs no change.
- In `tests/factory_dashboard/test_thread.py`, `_asking` stores a reply with a question on point 4, and `_taps` reads the pressed options. `test_send_posts_the_answer_as_the_points_comment` asserts that nothing is pressed after Send: when an option was tapped, that line now expects the second option pressed. Change nothing else in it.

### Done when
- on an older reply, the option the owner tapped has `aria-pressed="true"`, the pressed look and the words "You chose"; the others have neither, and all stay switched off
- the lead's pick, when tapped, shows both "You chose" and "Lead's pick"
- words the owner added after the option don't stop the mark
- right after Send, before the runner takes the message, the option reads "You chose · on its way" with a dashed hazard edge; once taken, "You chose" with the solid one
- a waiting message being cancelled marks nothing; one being edited keeps its mark
- a question left alone, or answered in words only, has no mark
- a comment marks a point only when that point is a question with options and the comment's first line is exactly "Chose: " and one of its labels; a label that begins with another option's label marks only its own
- an answer marks the nearest reply with points before it, and no other reply with the same question; a lead's line without points in between changes nothing
- a waiting send-back whose comment on key point 4 reads "Chose: <label>" marks nothing on the reply's point 4
- while the options can be tapped, they look and work as today
- a proposal's page draws its choices as today
- at 390 px the marked question passes the layout check
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
