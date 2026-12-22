# Review: F400 Pausing keeps the top bar's job time and attempt, and nothing moves

- **Status:** done, signed off by the owner on 2026-12-22.

**Status:** round 1 done, ready for sign-off.

### 1. What changed
- On a desktop, pressing ⏸ while a ticket's job runs no longer drops the "Job" plate: it keeps the job's time and attempt (e.g. "12 min · attempt 2 of 3") until the job ends.
- The sign stays where it was at the tap, dimmed and not pressable, instead of vanishing and coming back at the next refresh; on a phone, the tapped words keep the job's line and "Computer on …".
- The after pictures show the bar running with no pause asked (the sample data has no pause in flight), so they can't show the change; no mock-up.

### 2. How to test it yourself
1. On the desktop, wider than 1200 px, wait for a developer ticket to run (the bar says "Running: … · <ticket>" with a Job plate).
2. Press ⏸: the words say "Pausing after <ticket>" with the dashed edge, the sign stays (dimmed), and the Job plate still shows the time and attempt.
3. Wait for the next refresh: the sign becomes ▶ and the plate keeps counting.
4. When the job ends: the bar says "Paused by you since …", with no plate.
5. On the phone, during a run, tap the dot, then ⏸: the job's line and "Computer on …" stay under the words.

### 3. Done when, as of now
- **Met:** f400-01 and f400-02 are merged (plus two test fixes from the checkpoints).
- **Met:** with a pause asked and a job still running, the bar keeps the Job plate, with the same time and attempt as without the pause, on `/`, `/planning` and the refresh (tested).
- **Met:** the sign stays at the tap (disabled, `aria-disabled`) and the next refresh brings ▶; the phone's job line and "Computer on" lines stay (browser tests).
- **Your check:** "nothing to the right of the words jumps": the words themselves get a few characters longer or shorter ("Running: …" to "Pausing after …"), so the plate and the sign move by that much. The card accepted this, but look at it on the real screen.

### 5. Decisions made along the way
- **The tap disables the sign on resume too, not only on pause.** The tap script is shared by both signs, so ▶ also stays in place, dimmed, until the next refresh. *Developer, f400-02.*
- **The review dropped the sign-position checks and a repeated resume test.** Both read the sign's position after the tap, so they could never fail; what stays in force is the check that the sign is still there and disabled. *The review.*

### 6. What next
- **Factory:**
  > A milestone whose tickets all passed first time with clean checkpoints shouldn't wait days for Claude's weekly limit before its review: let it go ahead to sign-off with a lighter check.
  > When a pause is asked and the post fails, the top bar's sign stays dimmed until the next refresh: re-enable it in the failure handler in `base.html`, so "try again" can be tried at once.

### 7. Left for later
- `test_the_disabled_sign_has_opacity_and_no_pointer_events` checks the CSS text rather than how the sign looks; it's harmless, so it stays.

### 8. How the work went
- The local model built both tickets and both test fixes at the first attempt (about 85 min of model time). Both checkpoints asked for more tests, and the second round of tests added a position check that could never fail. Checkpoints should judge whether a test can fail, not only whether it exists.
  > Remember (engineering): a test of "it doesn't move" measures before the action and after it; two measures taken after it prove nothing.

### 9. What clogged the factory line
- The review waited about 92 hours (18 Dec 01:07 to 21 Dec 21:38) for Claude's usage limit after the code was done. The fix is the first Factory plant under 6.

<!-- runner report -->
<!-- /runner report -->
