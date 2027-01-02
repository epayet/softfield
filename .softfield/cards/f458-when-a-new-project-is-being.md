# Milestone F458: A new project's setup asks its open questions as choices you can tap

> **State:** ready · **Origin:** review · **From:** F67 · **Edited:** no
> Planted by the owner on 2026-12-27.

## Notes
When a new project is being set up, let the setup's open questions come as choices I can tap, with the lead's pick pressed: runner/instructions/bootstrap.md still shows key points without a kind.

## Outcome
When you start a project from the Projects page, the review of its ADR 00 reads like any other proposal: information first, then what needs a look, then each open question as buttons with the lead's pick pressed. Leaving the pick and accepting agrees with it; tapping another option sends it back and the lead reworks the setup.

## Decisions
- **D1: one rule, one place.** The planner's rule on key points (the three kinds, their order, a choice's options and pick, plain words) becomes a constant in `runner/prompts.py`, as `PLAIN_MEMORY` is. The planner's prompts and the setup's prompt (`SETUP`) both paste it; the guide points at it and doesn't repeat it.
- **D2: an open question the setup went ahead on is a choice** among ADR 00's key points. ADR 00 and the skeleton are written with the pick, so accepting needs no further change. It isn't asked a second time as a point of the reply; the reply's summary names it by its title (the review, 2027-01-02).
- **D3: what stops the setup stays a written question**: npm is missing, or the language can't be set up from the page. No pick has been built, so accepting would approve nothing that works.
- **D4: only the Projects page's setup changes.** The terminal session (`softfield init`) asks in the chat, as now.
- **Builds on:** F67's kinds and choices. **Makes removable:** the guide's line asking for "your recommendation and the alternatives" as a `question` point, replaced in the same ticket.

## What the code says (2026-12-27)
- `run_setup` (`runner/planner_job.py`) reads the reply with `planner.parse_reply`, so kinds, options and pick are already checked there.
- The setup's ADR 00 opens on the same `factory_dashboard/templates/proposal.html`, which already draws choices.
- `_send_back` (`runner/threads.py`) turns "Chose: …" into a message with the key point's number and title; `_setup_said` hands it to the next setup round. Nothing to build there.
- What's missing is the wording: `bootstrap.md` "From the Projects page" items 6 and 7 and its example block have no `kind`, and `SETUP` doesn't carry the planner's rule.
- Of the 7 setup replies so far that listed ADR 00 (5 projects), 3 asked an open question, each with options (a), (b) written in prose: waifu-gallery (where images come from), wardrobe-teller (ready-made or own clothes), squash-coach (where trainees open it).
- Known risk, as for every planner reply since F67: a badly formed choice makes the whole block unread, so that round has no Accept button until a new message. The rule and the example go in together to keep it rare.
- `runner/prompts.py` is 1,227 lines (limit 2,000) and `tests/runner/test_prompts.py` 1,509 (limit 4,000): no split needed.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | setup-questions-as-choices | L | 2 | – | D1 to D4 (protected: `runner/`) |

## How to test
Start a small project from the Projects page and leave something open in the idea (who uses it, or where it runs). On its first card, open ADR 00's review: the open question is under "Your choices" with "Lead's pick" pressed. Tap another option: Accept gives way to "Send 1 change back".
