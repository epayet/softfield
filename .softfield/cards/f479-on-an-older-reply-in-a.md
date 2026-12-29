# Milestone F479: Mark the option I tapped on an older reply's questions

> **State:** ready · **Origin:** review · **From:** F459 · **Edited:** no
> Planted by the owner on 2026-12-29.

## Notes
On an older reply in a conversation, mark the option I tapped on each question, so I can see what I chose without looking for my message.

## Outcome
Open an older reply in a conversation: on each question you answered with a tap, your option keeps its pressed look and says "You chose".

## Decisions
- **D1 The mark:** the pressed look the option had when tapped (`aria-pressed="true"`), plus the words "You chose", beside "Lead's pick" when they are the same. The option stays switched off.
- **D2 When:** wherever a thread's options are switched off: an older reply, and the latest one from the moment the owner presses Send. Until the runner takes the message it reads "You chose · on its way", with a dashed hazard edge. While the options can be tapped, nothing changes.
- **D3 Read from the messages, nothing stored:** an owner's comment "Chose: <label>" answers the nearest lead reply with points before it. It marks point N only when that point is a question with an option of exactly that label. So answers already sent are marked too.
- **D4 Only a tap is marked:** a question left alone, or answered in words, stays unmarked. Words added to an option stay in the owner's message.
- **Builds on:** F459's options, `factory_dashboard/templates/_partials/choice_options.html` and the pressed style. **Makes removable:** nothing; no table, setting or script is added.

## What the code says (2026-12-29)
- F459's D5 switches the options off on an older reply, and `thread.html` passes `bare=true`, so none is ever drawn pressed by the server.
- An owner's message keeps its comments as `{"n", "comment"}` (`_plan_message` in `runner/threads.py`); `factory_dashboard/static/choice.js` writes "Chose: <label>", then the added words on the next line.
- A send-back on a proposal is stored as plain text with no comments, so it can't be mistaken for an answer once taken. While it waits, `thread_page` shows its comments under key-point numbers: the marking must run before those join the list.
- One stored reply has a question with options so far (F464, 28 December), and the owner answered it in words. No tapped answer is stored yet, so the review's pictures may show no mark: the browser tests carry it.
- `tests/factory_dashboard/test_thread.py` has 1,876 lines (limit 4,000), and both Python files are far under 2,000: no split first.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | mark-the-tapped-option | D | 3 | – | D1 to D4, after the mock-up |

Mock-up: [`f479-mockup/your-answer.html`](f479-mockup/your-answer.html). Not opened in a browser by the lead.

## Before and after
- `/planning/f464`, tap "Earlier in this thread"

## How to test
On a card where the lead asked a question with options, tap one and press Send. The option reads "You chose · on its way" at once. When the lead has answered, open "Earlier in this thread": the option on the older reply reads "You chose".
