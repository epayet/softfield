# Milestone F443: Two waiting tickets write their rules in the file Softfield's jobs read

> **State:** ready · **Origin:** review · **From:** F301 · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
Two waiting tickets, f215-02 and f37-01, still change `runner/instructions/author/owner.md`, but the rules they mean are in `.softfield/project.md` since F180: replan both before they run and block as f301-02 did.

## Expected outcome
The two waiting tickets write their rules where Softfield's jobs read them, `.softfield/project.md`: the factory theme without a grid (F215, A plain floor), and a few words beside every number (F37, Every number the lead writes says what it is). Neither stops for a missing rule, and neither writes one where nothing reads it.

## Done when
- `.softfield/project.md` is the file both tickets change, or, for one that ran first, already holds its rule, once.
- `runner/instructions/author/owner.md` gains neither rule.
- The docs of F215 and F37 name the right file, so their reviews check the right one.

## Decisions
- **D1 f215-02, reworked.** In its `files:`, `.softfield/project.md` replaces `runner/instructions/author/owner.md`; F81's doc and the test stay. Its first Context bullet becomes: in `.softfield/project.md`, the "Factory theme" bullet, "thin rules and a faint grid, corner ticks" becomes "thin rules (no grid on the floor: owner, 2026-11-04, F215), corner ticks"; in "Ornament never looks like a status" under it, "ticks, stripes, grid and plate headers" becomes "ticks, stripes and plate headers". Nothing else in the file changes. The F81 bullet stays as it is.
- **D2 f37-01, reworked.** In its `files:`, `.softfield/project.md` replaces `runner/instructions/author/owner.md`; `runner/prompts.py` and its test stay, and so does the bullet on the planner's line. Its rule is this bullet, word for word, right after "The dashboard (owner, 2026-10-02)" in `.softfield/project.md`:

  > - **A number comes with its name** (owner, 2026-10-26, F37): a card goes with its title ("F22, Archive at the bottom"), a ticket or an ADR with a few words saying what it is ("ADR 29, the lead looks at a blocked ticket"), and a decision is said in words, never "D2" alone. Link it where a link works.

  Its first Done when names `.softfield/project.md`. No test reads the live `.softfield/project.md` (F388): the ticket's test holds the planner's prompt only.
- **D3 If one ran first.** f37-01: its rule is taken out of `runner/instructions/author/owner.md` and D2's bullet goes into `.softfield/project.md`. f215-02: D1's two edits are made in `.softfield/project.md` if they weren't. Where the rule is already right, nothing changes.
- **D4 The two cards' docs.** F215's third Done when line, and F37's D1 and its table's row 01, name `.softfield/project.md` in place of owner.md.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | repoint-two-stale-tickets | lead | 2 | – | D1–D4 |

## What we know (2026-12-26)
- **Why a ticket and not a replan:** an approval refuses a plan branch that changes another card's ready ticket (`_why_not` in `runner/requests.py`). A lead ticket may: f219-02 rewrote f9-29 the same way.
- **The order:** an approved plan goes last on the board. F37 is 7th and F215 10th in `.softfield/order.txt`, so both tickets run before this one unless the owner moves F443 up. Neither can be made to wait for it from here. Hence D3.
- **What each does unchanged:** f37-01 wouldn't block. It would add its rule to the author's default, which `_authors` in `runner/prompts.py` skips when `~/.config/softfield/owner.md` exists, and it does on this machine (the Memory page shows it). f215-02 finds no "Factory theme" in the author's file: it may stop, or change only F81's doc.
- **Why `.softfield/project.md` for F37's rule:** every Claude job on Softfield reads it. No one section of `runner/instructions/lead.md` reaches the planner, the reviews and the escalations alike (`SECTIONS` in `runner/prompts.py`). On other projects only the planner's line carries the rule.
- **Left alone:** f21-03-trim-owner in `.softfield/tasks/later/` also names the author's file, rightly: it trims that file, and is set aside.
