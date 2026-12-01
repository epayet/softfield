# ADR 39: Bound the run logs under `.softfield/var/runs/`

- **Status:** Accepted (by the owner, 2026-12-01)
- **Date:** 2026-10-30, revised 2026-12-01 (F325)
- **Deciders:** project owner (accepts), Claude (drafts)
- **Evidence:** F175 (owner, 2026-10-26: the disk fills while the factory runs) and F325 (owner, 2026-12-01: "var/runs take a lot of disk space and grows. does it need to"). `softfield look disk`: 773 MB in 3,096 files on 2026-10-30, about 800 MB on the disk on 2026-11-03, **1.7 GB in 5,171 files on 2026-12-01**. It doubled in a month: about 30 MB a day, 1 GB a month, and nothing bounds it. `/tmp` was fixed by F175.

## Context
- Each run folder holds every job's full log: Claude's stream-JSON transcripts (`claude-*.log`), OpenCode's (`opencode-N.jsonl`), the gates' and checks' output, diffs, notes.
- **Who reads them, and when:**
  - while the job runs, and in the next few days: the escalation and direction jobs, the lead looking at a blocked ticket (ADR 29), the milestone's review;
  - weeks later, rarely: the lead's own analyses (F93 read two weeks of OpenCode logs, F177 a month of planner logs);
  - `runner backfill`, only for runs from before the metrics database recorded its own (F1 era): every newer run is left alone by it.
  - The dashboard reads none of them: the job page shows the log's path only. What the owner sees (tokens, cost, outcome, gates) is in the metrics database, backed up daily.
- So the factory needs the logs readable for a couple of weeks, and only kept after that.

## Decisions
1. **A run folder in which nothing changed for 14 days has its files compressed,** each file on its own (`claude-lead-ticket-….log` → `claude-lead-ticket-….log.gz`), so `zgrep -r` and `zcat` still read them. JSON and text logs shrink about ten times: the folder should fall from 1.7 GB to a few hundred MB and then grow a few MB a day. Nothing is deleted.
2. **The runner does it when a session opens its run folder** (`runner/session.py`, beside the F175 housekeeping), never touching that folder, `state.json` or a file already compressed. A failure on one file is skipped and logged, never stops the session.
3. **What reads old logs reads both forms:** `runner backfill` opens `.gz` like the plain file, and the job page shows the path that exists now.
4. **Deleting old logs is turned down** for now: compressed, a year of logs is about 1 GB, and deleting would need the daily backup to take them first (it holds the metrics database only, `runner/backup.py`).

**Settled with the owner:** (waits for their answers on F325's thread).

## Alternatives turned down
- **Leave it:** 1 GB a month, silent.
- **Delete after N days or on a size cap:** loses the lead's later analyses (F93, F177) and needs the backup first.
- **One archive per run folder (`.tar.gz`):** fewer files, but `zgrep -r` can't read inside it and backfill would need tar.
- **Compress at once, when the job ends:** the lead's Read tool can't open a `.gz`, so escalations, replans of blocked tickets and reviews would lose their logs.

## What doesn't change
The metrics database, planning threads, requests and ratings; the runner's `/tmp` folders (F175); what the jobs write.
