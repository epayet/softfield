# Milestone F389: Pre-flight skips runtime files under .softfield/var/

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-10.

## Notes
lead suggestion:  The f325-01 ticket names .softfield/var/runs/state.json, a runtime file git doesn't track, so test_queued_tickets_name_only_what_exists_or_an_earlier_ticket_creates fails in any fresh clone or worktree and only passes in the runner's own folder. Pre-flight should refuse or skip paths under .softfield/var/, and the ticket should name the file without needing it to exist. -- i'm not sure i understand it and whether it's a good idea
