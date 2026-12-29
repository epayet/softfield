# Milestone F471: A blocked ticket shows on its card's conversation, with a red side

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2026-12-29. Base: git tag `f471-i-don-t-think-the-blocked-start`. Report: [`.softfield/reviews/f471-i-don-t-think-the-blocked.md`](../reviews/f471-i-don-t-think-the-blocked.md).
> Planted by the owner on 2026-12-28.

## Notes
I don't think the blocked ticket section is helpful in planning. The button to approve fix is filled in only once the lead has looked and the milestone actually shows up twice with a replan below too. The normal replaon has note context behind the fix and the conversation. Let's get rid of the blocked ticket section that'll be simpler and maybe style the milestone a but different conversation if it's about fixing a blocked ticket, like a red side on the unique conversation? Doesn't have to show up first I assume this will make the code simpler

## Expected outcome
The Planning desk has no Blocked tickets section. A blocked ticket shows once, on its card's conversation, which gets a red side and a line naming the ticket and why it stopped. The fix is approved where every other replan is.

## Done when
- The desk has no "Blocked tickets" group, and a blocked ticket is listed and counted once.
- A conversation about a blocked ticket has a red side and a "Blocked ticket" line with the ticket and its reason, opening the ticket's page.
- While the lead is still looking, that conversation is dashed and not counted.
- A blocked ticket with no conversation on the desk (a bug, an archived conversation) has a red row of its own, opening its page.
- Try again, Set aside and Approve the lead's fix still work on the ticket's page.

## How to test
Open Planning while a ticket is blocked: its card's conversation is under Your answers wanted with a red side. Tap the red line: the ticket's page has the buttons. Tap "replan": approve the fix there.

## What the code says (2026-12-28)
- **Shown twice.** `desk` in `factory_dashboard/planning.py` builds a `blocked` group from `_blocked` (`factory_dashboard/blocked.py`), and the same card's conversation and replan come from `_answers_wanted` and `_with_proposals`. On 28 December f81-13 made two of the nine things counted on the desk.
- **The lead always answers, soon.** 26 tickets were blocked since 28 October, in five projects; all 26 got a reply on their card's thread. Half came within 3 minutes, 20 within 4, and the slowest took 7 hours. None was a bug.
- **A conversation can be missing:** `_look_at_block` in `runner/ticket_checks.py` posts nothing for a bug (it has no card) nor without the metrics database, and the owner can archive a thread while its ticket is still blocked. The section was the only place on the desk for these.
- **The ticket's page already has all three buttons** (F170), from `get_blocked_info`. That function stays.
- **The row while the lead looks** is already dashed, and says "looking at the blocked ticket" (`factory_dashboard/coming.py`).
- **Phone notifications don't change:** `block` sends "A ticket needs your decision" at once, opening the Overview, then the lead's look sends its own, opening the thread. The first now comes before there is anything on the desk to decide.
- **Related cards:** F106 made the section, F170 put the fix's button in it, F457 is adding the job's words to it. None repeats this card.

## Decisions
- **D1 The mark.** `DeskItem` gets `blocked`, the card's blocked tickets as desk items. A function in `planning.py`, `_with_blocked`, puts each item of `_blocked` on the answers row of its `fix_card`. It runs after `_acted_on`, so a pressed Try again or Set aside shows in the line's words.
- **D2 The look.** The side and the line use `--fail`, because this is a status, and the line says "Blocked ticket" in words. The red side wins over the star's edge and the dashed edge; the star's stamp and tint and the dashed sides stay.
- **D3 No conversation, a row of its own** in Your answers wanted, after the conversations that were answered and before the dashed ones. It links to the ticket's page and has no star, since a star belongs to a thread.
- **D4 The section goes,** with its buttons, its script and its styles, and with what only it read: `fix_first_point`, `fix_replan`, `lead_replied` and `said` on `DeskItem`, and the Approve wording in `_acted_on`. `BlockedFacts` keeps its fields for the ticket's page.
- **D5 The job's own words** (F457) aren't on the desk: they are on the ticket's page and in the conversation, each one tap away.
- **Builds on:** `_blocked`, `_acted_on`, the desk box (F210). **Makes removable:** the group and everything in D4, removed by ticket 02.

## Left out
- **The thread's page** is unchanged: the runner's message about the block is already there.
- **The ticket's page** keeps its panel, the only place for Try again and Set aside.
- **The first phone notification:** offered as an idea to plant.

## Before and after
- `/planning`

It shows the change only while a ticket is blocked; if none is at the review, the pictures will match and the tests are the evidence.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | blocked-marks-its-conversation | D | 4 | f457-03 | D1, D2 |
| 02 | no-blocked-section | L | 4 | 01 | D3, D4, D5 |

01 waits for F457's last ticket: f457-02 adds the job's words to the section, and the facts it adds are what the ticket's page (f457-03) reads. 02 is the lead's because most of it is deleting code and moving the tests that also guard the ticket's page.
