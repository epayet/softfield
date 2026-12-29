# Milestone F459: Tap an answer on a question the lead asks in a conversation

> **State:** done · **Origin:** review · **From:** F67 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-29. Base: git tag `f459-let-me-tap-an-option-on-start`. Report: [`.softfield/reviews/f459-let-me-tap-an-option-on.md`](../reviews/f459-let-me-tap-an-option-on.md).
> Planted by the owner on 2026-12-27.

## Notes
Let me tap an option on a thread's question points too, as I can on a proposal's choices, instead of writing a comment.

## Outcome
When the lead asks you to pick between options in a conversation, the options are buttons under the question, with the lead's pick marked. You tap one and press Send. Typing is only for an answer that isn't in the list, or to add something.

## Decisions
- **D1 The point's fields:** a point whose `outcome` is `question` may carry `options` (2 to 4 of `{label, text}`) and `pick`, as a `choice` key point does (F67 D4), checked by the same function. An open question with no list of answers ("What computer does your friend have?") stays as today.
- **D2 A fault costs only the buttons:** a key point's bad choice makes the whole block unread, and stays so. On a thread's point, bad options are left out, the point's answer ends with "(Its options couldn't be read.)" and the reason goes to `Reply.ignored`, so the rest of the reply shows. A `remember` point without a suggestion line reports through `ignored` too: today it sets `note`, which drops every point.
- **D3 Nothing is pressed before the owner taps** (their choice on the plan, this is the lead's pick): the pick is marked "Lead's pick". A thread may have no Approve under it, so with the pick already pressed, "yes" would have nothing to send: `planner.message` refuses a message with no words and no comments. A question left alone still follows the pick. A second tap takes the answer back.
- **D4 What is sent:** the point's comment, "Chose: <label>", then on the next line what the owner adds, as on a proposal. No new request kind and no change to how the message is read. Words alone, with no option, are a plain comment.
- **D5 The options stay readable:** an older reply, or one already answered, shows them switched off. A thread's history (`planner.history`, for a job with no session) and its export carry them, since the answer's text no longer does.
- **D6 A question is asked once:** when a plan in the same reply carries it as a `choice` key point, the thread's point only names it, with no options. It keeps its `question` outcome, which `build_hold` reads.
- **D7 One choice, one place:** the options' markup and script move out of `proposal.html` into a partial and a static file, which both pages use.
- **Builds on:** F67's choices, F210's comments kept in the tab. **Makes removable:** the choice's markup and script inside `proposal.html`, removed by ticket 02.

## What the code says (2026-12-27)
- `runner/planner.py`: `_outcomes` checks a point's `outcome` and `proposal` only; `_kind` checks a key point's options. Unknown fields on a point already pass through to the database and the page.
- `factory_dashboard/templates/thread.html`, macro `draw`: a point has its answer, its action and a Comment… fold (`textarea.comment`), drawn only on the latest reply while no reply is on its way. The form gathers every `textarea.comment` on the page.
- `factory_dashboard/static/deck.js` keeps each `textarea.comment` in the tab, fires `comments-restored`, and runs again after each redraw (`htmx:afterSettle`). The proposal's choice script binds each point once at load, which isn't enough on a thread: its conversation is redrawn in place. Hence listeners on the document.
- `window.nothingToLose` (`base.html`) holds the page's refresh while any textarea differs from its default, hidden ones too, so a tapped answer isn't redrawn away.
- **How often:** in the last 30 days, 67 replies asked 83 questions; at least 39 had their alternatives written in the text (a rough search for "(a)", "A)", "alternative", "other choice"). 10 of the 67 replies had no proposal, so no Approve.
- A bad `remember` line has never happened in the stored replies (0 found); D2's second half is prevention.
- No split needed: `runner/planner.py` 1,435 and `runner/prompts.py` 1,227 lines (limit 2,000), `tests/factory_dashboard/test_thread.py` 1,618 (limit 4,000).
- F458, A new project's setup asks its open questions as choices you can tap, is the setup's own instructions and the review page: another change, not a repeat. It moves the planner's rule on kinds into a constant in `runner/prompts.py`; neither card waits for the other.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | options-on-a-question | L | 3 | – | D1, D2, D5's history and export, D6 (protected: `runner/`) |
| 02 | one-choice-for-both-pages | D | 3 | – | D7, a refactor |
| 03 | tap-an-answer-on-the-thread | L | 4 | 01, 02 | D3, D4, D5 on the page, after the mock-up |

Mock-up: [`f459-mockup/question-options.html`](f459-mockup/question-options.html). Not opened in a browser by the lead.

## Before and after
- `/planning/f459`

## How to test
Ask the lead something with two possible answers on any card. Its question shows the options as buttons, none pressed, one marked "Lead's pick". Tap one: the line above the reply box says "1 of 1 answered". Tap it again: "0 of 1". Tap, press Send: your message shows "On N: Chose: …", dashed until the runner takes it, and the lead's next reply follows it.
