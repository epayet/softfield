# Milestone F457: A ticket blocked with nothing changed says why, in the job's own words

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2026-12-29. Base: git tag `f457-when-a-lead-ticket-is-blocked-start`. Report: [`.softfield/reviews/f457-when-a-lead-ticket-is-blocked.md`](../reviews/f457-when-a-lead-ticket-is-blocked.md).
> Planted by the owner on 2026-12-27.

## Notes
When a lead ticket is blocked because it changed nothing, show the job's own last words as the reason on the desk and on the card's thread, cut to a few lines, instead of only 'the lead ticket changed nothing' suggestion from the split tickets work

## Expected outcome
When a lead ticket stops without changing anything, the desk, the ticket's page and the card's thread show what the job said, cut to a few lines, under the runner's own reason. The whole message is kept in the run's folder for the lead who looks at the block.

## Done when
- A lead ticket blocked because it changed nothing shows "The job said" with its words on the desk and on its own page, and the same words in the runner's message on the card's thread.
- The words are plain text of at most 400 characters, cut between words with "…".
- "N tickets wait behind it" still shows beside the runner's reason, not after the job's words.
- A job that left no words, and a block for any other reason, look as they do today.
- The lead who looks at the block finds the whole message in the folder the runner names.

## How to test
It shows at the next block of this kind (17 since 28 October, in every project). Open the desk: under the ticket's name, "The job said" gives the reason. Tap the ticket: its page says the same.

## What the code says (2026-12-27)
- **Where the words are lost.** `_settle_lead_task` in `runner/lead_job.py` calls `block` with the fixed sentence "the lead ticket changed nothing". The job's last message is `JobResult.text`, in hand in `run_lead_task` and `_settle_or_step_up`, but only its session id is passed on.
- **What the sentence reaches.** `block` in `runner/ticket_checks.py` writes it to the ticket's footer, the commit, the session report, the owner item (the desk and the ticket's page read it, through `get_blocked_info`) and `planner.look_text` (the thread's message, which is also the planner job's prompt). `owner_items` in `runner/owner.py` writes the owner item again from the footer at a milestone's verdict, so the words must be in the footer too.
- **The folder named is empty.** The look says "its run's logs are in …/<ticket>", but a job that changed nothing never reaches check-all, so nothing is written there; its log is one folder up (1.1 MB for f446-01, 1.6 MB for f277-01). It also says "Its work is on task/…" when the branch holds none.
- **The first sentence isn't enough.** Of five last messages read (f446-01, f277-01, f303-01, f197-04, f342-04), two open with "I changed nothing … can't be done as written" and give the reason only in the next paragraph. The reason is within the first 400 characters of all five.
- **How often:** 17 owner items with this reason since 2026-10-28, 6 of them since 20 December.
- **Asked for before:** the leads on F277, F342 and F446 each suggested this text. F274 (a command prefix that can't match) and F106 (blocked tickets on the desk) are related and done; no open card asks for it.

## Decisions
- **D1 The cut.** One function in `runner/ticket_checks.py`, `last_words(text)`: code blocks and tables left out, bold, code, heading and list marks and link targets removed, all on one line, at most `LAST_WORDS = 400` characters, cut between words with "…". Empty for an empty message.
- **D2 Where they are kept.** `block` takes the words as an optional keyword, `said`. The footer gets its own `said:` line after `reason:`; the owner item's text is today's line, then a newline and the words; `look_text` puts `It said: “…”` on its own line. `reason`, the commit, the console and the report don't change. The verdict (`runner/owner.py`) reads `said` back from the footer, through the same `blocked_text`.
- **D3 The whole message** is saved as `final-message.md` in the ticket's log folder, the one the look names. A branch with no change is deleted, so the look says "It left no branch".
- **D4 The prompt.** `LEAD_TICKET` asks a job that changes nothing to open its final message with the reason, in two or three plain sentences, because the owner reads them.
- **D5 On the pages.** `BlockedFacts` gets `said`, what follows the item's first newline; `reason` stays the first line. Both pages draw it as the mock-up does, in ink, never a status colour, and it stays once the lead's fix has arrived (F446's came within two minutes).
- **Builds on:** `block`, `look_text`, `get_blocked_info`, F170's panels. **Makes removable:** nothing; it adds a footer line and a field, no table, setting, job kind or page.

## Left out
- **Other blocks** (check-all failed, a clash): their reason already says what failed.
- **The thread's page** needs no change: it draws the runner's message as written.

## Before and after
- `/planning`
- `/tickets/f446-01-tests-named-after-scripts`

Both show the change only while a ticket is blocked this way; if none is at the review, the pictures will match and the tests are the evidence.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | keep-the-jobs-last-words | L | 4 | – | D1 to D4; the thread shows them |
| 02 | job-said-on-the-desk | D | 4 | 01, f446-06 | D5, the desk |
| 03 | job-said-on-the-ticket-page | D | 3 | 02 | D5, the ticket's page |

02 waits for F446's move of the blocked tickets' code into its own module, so it isn't written in one file and moved the next day.
