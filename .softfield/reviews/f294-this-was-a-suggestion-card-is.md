# Review: F294, Sonnet takes Qwen's hard tickets and second tries, before Opus steps in

- **Status:** done, signed off by the owner on 2026-12-02.

**Status:** review done after round 1: ready for your sign-off. The review fixed its five findings itself, including turning the change on: the `[roles] last-attempt` switch had never been set.

### 1. What changed
- A developer ticket that Qwen fails twice now gets its third try from Sonnet, doing the work itself, in the place Opus's direction had. Opus writes no direction any more and never rewrites a ticket.
- While Claude is out, that ticket waits, and the line goes on with other work. Only when nothing else can start does Copilot write a few lines of advice and Qwen take the third try with them (or alone, if Copilot can't run).
- The board reads "developers tried … · waits for Sonnet's last try", and the line's belt "failed twice: Sonnet's last try · 3×: escalation".
- Each weekly report lists the week's third tries by who took them (Sonnet, Qwen after Copilot's advice, Qwen alone), how many passed and their dollars with the escalations that followed, against the $1.59 a ticket they cost before.

### 2. How to test it yourself
1. On the Jobs page, find the next developer ticket that fails twice: its third job reads `last-attempt` by Sonnet, "takes attempt 3 in the direction's place".
2. On the Board's developers view, while that ticket waits its turn, its card reads "waits for Sonnet's last try".
3. When Claude is at its limit and the Queue shows nothing else that can go, "Next:" names that ticket's last attempt, "Copilot's direction, then the local model".
4. Open next Monday's weekly report: it has a "Last attempts" line and compares them with $1.59 a ticket.

### 3. Done when, as of now
- **Met:** with Sonnet listed first, attempt 3 goes to Sonnet even while lead tickets wait and the 5-hour window is past half (tested). It is live since this review set the switch; no ticket has reached attempt 3 since. **Your check:** the first one on the Jobs page.
- **Met:** with Claude out, the ticket waits and the line goes on (tested).
- **Met:** with Claude out and nothing else able to start, Copilot advises and Qwen takes attempt 3; without Copilot, Qwen alone (tested). It hasn't happened live yet.
- **Met:** no Opus direction since 12:30 today, no ticket repair, and the board's words (tested, and the queue has no waiting row to show it live).
- **Met:** the weekly report's attempt-3 line (tested); the first report to carry it is next Monday's.

### 5. Decisions made along the way
- **The review turned the change on.** D6 left the `[roles] last-attempt` line to a terminal session, and none came, so for ten hours attempt 3 went to Qwen with no help at all, and all four failed. The review set Sonnet first, then Qwen, on this machine. *The review.*
- **Copilot's direction is its own small job, not run through the pre-review's reader.** D4 said to run it through `_read_only_review`, but that one reads findings and belongs to no ticket; the direction needs a ticket's job row and a plain reply. *f294-06.*
- **The week of 30 Nov counts Qwen's last attempts after an Opus direction as "Qwen alone".** Only Copilot's direction counts as directed; the one week that straddles the change reads a little low for Qwen. *f294-05, kept by the review.*
- **The weekly report names models without their version** ("Qwen", not "Qwen3.6-35b-a3b"). *The review, on f294-05.*

### 6. What next
- **Factory:**
  - > Once no `direction` row is left in any project's queue, remove `OLD_DIRECTION`, `queue_kind` and the old-key migration in `_queue_parked` (runner/dispatch.py, runner/session.py), about 15 lines.
  - > A card's plan step that is "not a ticket", like a config switch, should still become a lead ticket after the code it waits for, so it can't be forgotten as F294's last-attempt switch was.
  - > On the Agents page, show each week's third tries by who took them, their pass rate and dollars beside the $1.59 baseline, so I can see whether Sonnet is worth it without waiting for the report.

### 8. How the work went
- The milestone's code was right and well tested, but half of it went live without the other half: Opus's direction was removed by f294-03 while the switch to Sonnet waited for a terminal session. A switch the plan depends on should be a ticket after the code it needs.
- Retiring a role takes a sweep beyond the code: the lead's own instructions, the workflow doc and the brief's sections still described the Opus direction.

### 9. What clogged the factory line
- f294-01 waited four hours for Claude's window before its 2-minute run (08:31 to 12:27).
- From 12:30 to the review, four attempt 3s ran on Qwen alone and failed, and Opus took them; fixed by setting the switch, and the Factory idea above.

<!-- runner report -->
<!-- /runner report -->
