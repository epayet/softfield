# F389: Pre-flight skips runtime files under .softfield/var/

The planning thread behind F389's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 12:43

> lead suggestion:  The f325-01 ticket names .softfield/var/runs/state.json, a runtime file git doesn't track, so test_queued_tickets_name_only_what_exists_or_an_earlier_ticket_creates fails in any fresh clone or worktree and only passes in the runner's own folder. Pre-flight should refuse or skip paths under .softfield/var/, and the ticket should name the file without needing it to exist. -- i'm not sure i understand it and whether it's a good idea

## The lead, 2026-12-14 20:01

> I explain the suggestion below and drafted a one-ticket fix for you to approve.
>
> 1. **What the suggestion means, in plain words**: Before a ticket runs, a check called pre-flight looks at every file path the ticket names in backticks and refuses the ticket if that file doesn't exist. This is meant to catch tickets that point at code that has since moved. There is also a test that runs this check on every queued ticket. The f325-01 ticket (part of F325, the card about run logs taking a lot of space) names `.softfield/var/runs/state.json`, only to say 'never touch it'. That file isn't kept in git: the runner writes it while it runs, so it only exists in the runner's own folder. Anywhere else the test goes red even though nothing is wrong. That includes the separate folders (worktrees) that terminal lead sessions work in, and any fresh copy of the repo. The runner itself never hits this, so nothing is blocked today. The cost is a confusing false failure in terminal sessions.
>    Action: Nothing. Point 2 is the fix.
> 2. **Is it a good idea? Half of it**: Yes to 'skip', no to 'refuse'. Some tickets rightly point the lead at run logs: f277-01 names two run folders, and bug-69 names the runs folder. Refusing paths under `.softfield/var/` would push the lead to hide where the evidence is. Skipping them is right: those files are the runner's working data and are never in git, so checking that they exist can't catch stale code. I also wouldn't just reword f325-01. That fixes one ticket and leaves the same trap for the next one that mentions a log or state file.
>    Action: One lead ticket, f389-01: pre-flight stops checking paths under `.softfield/var/` (one constant in `runner/tasks.py`), the one sentence in the task format that describes the check says so, and a test covers it. f325-01 stays as written. It's small (difficulty 2, about $0.35 on Sonnet).
> 3. **A small change to a gate**: Changes to how gates work normally need an Accepted ADR. I'm treating this as a bug fix, because a check that passes or fails depending on which folder it runs in is broken. In the runner's own folder, the only difference is that a ticket naming a missing runtime file now passes instead of going to the lead. If you'd rather treat it as a rule change, I'll write it as an ADR item instead.
>    Action: Nothing, unless you want an ADR.
>
> Proposals:
> - Pre-flight skips runtime files under .softfield/var/ (plan)
