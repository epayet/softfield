# Milestone F453: Fewer commits: the runner's bookkeeping stops filling main's history

> **State:** ready · **Origin:** owner
> Planted by the owner on 2026-12-26.

## Notes
The factory seems to make a lot of commits

## Expected outcome
Main's history shows the work and the owner's own acts, without the runner's bookkeeping between them: about 4 commits in 10 fewer. Nothing the factory records is lost.

## Done when
- A merged ticket is one commit: the code, and the ticket moved to `.softfield/tasks/done/` with its result.
- A run that ends makes no commit of its own; its session report is on this machine, in `.softfield/var/sessions/`.
- A review's end makes one commit (its numbers), with no "session report" and no "milestone verdict" commit beside it.
- A ticket's lines changed, which the savings are counted from, are the same as before.

## Decisions
- **D1 One commit per merged ticket.** The runner moves the ticket to `done/` and writes its result footer inside the squash merge, for a developer's merge, a lead ticket's and a branch the lead finished after an escalation. An escalation answered `implemented` already does this. The separate `runner: … done, merged as …` commit goes. A stop between the two can no longer leave a merged ticket in `ready/`.
- **D2 The ticket's own move counts no lines.** `Git.commit_size` feeds `lines_changed`, and the savings with it: the move and the footer are left out of it.
- **D3 Session reports leave git.** They go to `.softfield/var/sessions/`, which every project already ignores (`runner/templates/gitignore`), and a review's verdict is still added to the latest one. The old reports in `.softfield/sessions/` stay, since old reviews link to them.
- **D4 `close_session` still commits what it finds left over,** so a stray change never leaves main dirty and stops the next start. On a clean tree that makes no commit. A review commits its numbers before it closes its session, so they keep their own subject.
- **D5 Left as they are:** one commit per thing the owner does (planted, signed off, plan approved, the board's order), one per review round, checkpoint, card name and blocked ticket. Undoing one, a merge of cards, a review's rounds and the sign-off tags each find their own commit.
- **Builds on** `squash_merge` in `runner/gitops.py` and `.softfield/var/`. **Makes removable** `done_message` in `runner/messages.py` and the verdict's commit in `runner/owner.py`: both go in these tickets (ADR 52 item 5).
- History is never rewritten: code that reads old subjects keeps doing so.
- No ADR: the reports are still written after every run (ADR 02, ADR 14 item 16), only their folder changes. No mock-up: nothing changes on a page.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | one-commit-per-ticket | lead | 4 | – | D1, D2 |
| 02 | session-reports-out-of-git | lead | 3 | f453-01 | D3, D4 |

Both are the lead's: `runner/` is protected.

## What we know (2026-12-26)
- **Counted from `git log main --first-parent --since=2026-12-23`:** 835 commits in under four days. 390 are three kinds of bookkeeping: 177 session reports, 153 "done, merged as", 60 "milestone verdict". About 210 are the owner's requests and what follows from them (planted, named, approved, signed off, clean-ups gathered, the board's order), and about 227 are the work (ticket merges, review rounds, checkpoints).
- **What goes:** 153 done commits, 60 verdicts, and about 117 of the 177 session reports, since a review's end keeps one commit for its numbers. About 330 of 835, or 40%.
- **Why so many session reports:** a session ends whenever the runner restarts on its own new code and around each review, so on Softfield nearly every ticket has one. Many say "0 merged, 0 not".
- **Who reads the session reports:** the review's brief, for the existing tests a developer changed (`runner/prompts.py`), `record_verdict` (`runner/owner.py`), and people. No dashboard page reads them. Jobs, gates, tokens and dollars are in the metrics database, which is backed up daily; the report's own notes and its list of changed tests are only in the report.
- **Who reads "done, merged as":** nothing in `runner/` or `factory_dashboard/`; tests only. `_is_runner_commit` in `runner/milestone.py` skips every `runner:` subject and stays, for old history.
- **A review's numbers commit matters:** `_new_rounds` in `runner/milestone.py` finds the last stop by the commit that touched the card's `-metrics.md`. Today `close_session` sweeps that file into the "session report" commit; D4 gives it its own.
- **Related, not a repeat:** F312 (Tidier commit messages) changed what commits say, not how many there are.
