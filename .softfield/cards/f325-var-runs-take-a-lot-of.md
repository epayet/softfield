# Milestone F325: Run logs stop filling the disk: old ones compressed, none deleted

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-19. Base: git tag `f325-var-runs-take-a-lot-of-start`. Report: [`.softfield/reviews/f325-var-runs-take-a-lot-of.md`](../reviews/f325-var-runs-take-a-lot-of.md).
> Planted by the owner on 2026-12-01.

## Notes
var/runs take a lot of disk space and grows. does it need to

## Plan (lead, 2026-12-01)
- **Measured** (`softfield look disk`, 2026-12-01): `.softfield/var/runs/` is 1.7 GB in 5,171 files, up from about 800 MB on 2026-11-03: about 30 MB a day. Everything else the factory keeps is small (`/tmp` 2.7 MB, metrics database 15 MB).
- **Does it need to? No.** The logs are needed readable for a couple of weeks (escalations, blocked tickets, reviews); after that only kept, for the lead's rare analyses. What the owner sees on the dashboard is in the metrics database.
- **Fix:** ADR 39, revised: compress run folders untouched for 14 days, delete nothing.
- Ticket: `f325-01-compress-old-run-logs` (lead: `runner/` is protected).
- No mock-up: the only page change is the job page's log path gaining `.gz` once compressed.

## Decisions
- **D1: `compress_old_runs(runs_dir, keep, now)` in a new `runner/runlogs.py`.** It walks the run folders (direct subfolders of `runs_dir`), skips any whose newest file changed less than 14 days ago, and gzips every plain file in the rest, one by one (write `<name>.gz`, then remove `<name>`), leaving `.gz` files alone. It returns the number of files and bytes saved; a file it can't read or write is skipped and counted, never raised.
- **D2: called from `runner/session.py`** right after the session's run folder is made, with that folder excluded (`keep`). Logged in one line when it compressed anything ("compressed 312 old log files, 1.3 GB freed").
- **D3: readers take both forms.** `runner/backfill.py` opens `<name>.gz` when `<name>` is missing; `factory_dashboard/jobs.py` shows `log_path` plus `.gz` when only the compressed file exists.
- **Builds on** the run-start housekeeping of F175 (the per-job temp folders, D3's sweep). **Makes removable:** nothing.

## Measured after
- `softfield look disk`, 2026-12-17, after the first session on main: `.softfield/var/runs/` is **712.6 MB** in 6,197 files, against 1.7 GB on 2026-12-01 and about 2.1 GB expected by now at 30 MB a day. Nothing was deleted: every folder older than 14 days now holds only `.gz` files.
