# Milestone F313: The last attempt shows as attempt 1 after a restart

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-11-26.

## Notes
'attempt 1 of 3, the last' that does not make sense

## Expected outcome
A developer's attempt shows its real number everywhere: the last one always reads "attempt 3 of 3, the last".

## Why it happens
The words come from `attempt_words` in `factory_dashboard/overview.py`, which reads the job row's `attempt`. The runner writes that number from `next_number`, a count of the ticket's jobs in the current runner session only. When a ticket's direction makes it wait and the last attempt runs after a restart, the count starts again at 1. Seen on 2026-11-26: f199-02-strip had attempts 1 and 2 in run 1244 and its last attempt (log `opencode-3.jsonl`) in run 1263, written as attempt 1. Of the last 12 last-attempt rows, 5 say 1 and 1 says 2.

## Decisions
- **D1.** `_develop` (`runner/developer_job.py`) records the row with the attempt loop's own number, the one already in the log name and `in_flight`. `next_number` stays for the other jobs (bench, review, planner), which have no attempt of their own. Nothing new is built and nothing is removed. Past rows keep their wrong numbers: they're shown nowhere as a live attempt.

## Tickets
- f313-01-real-attempt-number (lead): the fix, tests first.

## Done when
- a last attempt that runs after a restart reads "attempt 3 of 3, the last" on the bar and the Now panel
