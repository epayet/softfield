# F330: Fix tickets that only change tests are always marked tests-only

The planning thread behind F330's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 17:38

> When a pre-review finding only touches files under tests/, its fix ticket should be marked tests-only whatever kind Copilot gave it, so it goes to Qwen instead of bouncing to an Opus escalation (f317-03).

## The lead, 2026-12-01 17:55

> I've drafted one lead ticket for this. The fix ticket will be marked tests-only whenever every file it lists is under `tests/`, whatever kind Copilot gave the finding. That matches the rule pre-flight already checks.
>
> 1. **Why f317-03 escalated**: Copilot called the finding on F317, Simpler tests: factory_dashboard/test_app.py, a code problem, not a weak test. The runner marks a fix ticket tests-only only when Copilot calls the problem a weak test, so it wrote f317-03 to change only tests/factory_dashboard/test_app.py without the tests-only mark. Pre-flight turns that exact case away, so it escalated before Qwen made a single attempt.
>    Action: Ticket f330-01.
> 2. **Let the ticket's files decide, not the finding's kind**: I'd go one step further than you asked: decide from the files the fix ticket ends up listing, not only from the finding's file. If the finding names a file that isn't in the repo, the ticket takes the files of the ticket at fault. f317-02's files were only tests, so the same gap would come back that way. Pre-flight uses the same test, so a fix ticket can't be stopped there for this reason again.
>    Action: Decision D1 in the card doc.
> 3. **The ticket's wording has to change too**: Today a tests-only fix says 'the code is right and its tests weak', and every fix asks for tests that 'fail without the change'. Neither fits cleaning up tests: a change that touches only tests can't make a test fail on main's code. A ticket that asks for the impossible sends Qwen in circles. So these tickets get a neutral line instead: 'they pass on main's code, before and after'.
>    Action: Decision D2, part of f330-01.
> 4. **Qwen may still struggle with tickets like f317-03**: The mark gets the ticket to Qwen, but f317-03 asks for about 26 route functions in a 5,000-line file to be rewritten. That is a big job for the local model. If it fails three times it escalates anyway, after the attempts are spent. I'd still make this change: a ticket that is never attempted is the worse outcome. If big fix tickets keep failing, the next step is to have them split up, not to send them straight to Opus.
>    Action: Nothing now. I'll watch the next fix tickets that only change tests.
> 5. **f317-03 stays with F317**: f317-03 is already escalated and belongs to F317's card, so this plan doesn't touch it. The new rule applies to fix tickets written after f330-01 lands.
>    Action: None here. It is handled on F317's thread.
> 6. **Built by the lead**: The runner's code (runner/) is protected, so this is one lead ticket of about 2 out of 5 for difficulty, covered by tests. Nothing changes on screen, so there is no mock-up.
>    Action: Approve to queue it.
>
> Proposals:
> - Fix tickets that only change tests are marked tests-only (plan)
