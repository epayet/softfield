---
id: f325-01-compress-old-run-logs
milestone: f325-var-runs-take-a-lot-of
difficulty: 4
depends_on: []
agent: lead
area: factory
files:
  - runner/runlogs.py
  - runner/session.py
  - runner/backfill.py
  - factory_dashboard/jobs.py
tests:
  - tests/runner/test_runlogs.py
  - tests/runner/test_backfill.py
  - tests/factory_dashboard/test_jobs.py
---

## Goal
Run folders under `.softfield/var/runs/` that haven't changed for 14 days have their files gzipped, so the folder stops growing by about 1 GB a month; nothing is deleted.

## Context
- The policy: `.softfield/adr/39-bound-the-run-logs.md` (Decisions 1 to 3). The joints: `.softfield/cards/f325-var-runs-take-a-lot-of.md` D1 to D3.
- Where the session makes its run folder: `runner/session.py` (`run_dir = cfg.runs_dir / …`). The F175 housekeeping to sit beside: `sweep_tmp` in `runner/procs.py`.
- Readers of old logs: `runner/backfill.py` (reads `claude-*.log`, `opencode-*.jsonl`, gates files, `review-*.json`), and `log_path` in `factory_dashboard/jobs.py`, shown by `factory_dashboard/templates/job.html`.
- `.softfield/var/runs/state.json` sits in `runs_dir` itself, not in a run folder: never touched.

## Done when
- `compress_old_runs` gzips every plain file of a run folder whose newest file is 14 days old or more, file by file (`x.log` → `x.log.gz`, the original removed only after the `.gz` is written), and the content reads back the same.
- A folder with one file changed less than 14 days ago is left whole; the session's own folder is never touched, nor `.gz` files, nor anything directly in `runs_dir`.
- A file that can't be read or written is skipped and counted; the session goes on.
- Opening a session compresses the old folders and logs one line with the count and the space freed, nothing when there was none.
- Backfill reads a run whose logs are only `.gz` the same as the plain one.
- The job page shows `…log.gz` when only the compressed log exists.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
