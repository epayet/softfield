# F325: Run logs stop filling the disk: old ones compressed, none deleted

The planning thread behind F325's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 13:38

> var/runs take a lot of disk space and grows. does it need to

## The lead, 2026-12-01 13:53

> I measured the folder and revised the old ADR 39 draft. The plan is one ticket that compresses old logs. That ticket passes every check but one: it waits until ADR 39 is accepted.
>
> 1. **How big it is and how fast it grows**: `softfield look disk` today: .softfield/var/runs/ is 1.7 GB in 5,171 files. On 3 November it was about 800 MB, so it grows about 30 MB a day, roughly 1 GB a month. Everything else the factory keeps is small: /tmp is 2.7 MB since F175, 'The factory cleans up its temp files', and the metrics database is 15 MB. Each run folder holds every job's full log: Claude's and OpenCode's transcripts, check output and diffs.
>    Action: Nothing; the measure is in the card doc.
> 2. **Does it need to grow? No**: The logs need to stay readable for about two weeks: escalations, a blocked ticket's replan and the milestone review read them. After that the lead only reads them now and then: F93 read two weeks of developer logs, F177 a month of planner logs. The dashboard reads none of them. What you see (tokens, cost, outcome) is in the metrics database, which is backed up daily.
>    Action: Revise ADR 39, 'Bound the run logs', which F175 drafted and left open.
> 3. **The fix: compress folders older than 14 days, delete nothing**: When the runner starts a session, it gzips every file in run folders where nothing has changed for 14 days. Each file is compressed on its own, so they can still be searched. Text logs shrink about ten times, so the folder should drop from 1.7 GB to a few hundred MB, then grow a few MB a day. The ten times is an estimate; the review measures the real number.
>    Action: One lead ticket, f325-01-compress-old-run-logs. It is a lead ticket because runner/ is protected.
> 4. **Compress after how long?**: I recommend 14 days. The lead's file reader can't open a compressed log, so a milestone still under review after 14 days would lose its older logs. 30 days is the safer choice and keeps about 1 GB uncompressed; 7 days frees the most but cuts it close for escalations.
>    Action: Choose 14 days (recommended), 30 days or 7 days. I'll put your choice into the ADR.
> 5. **Why not delete old logs?**: Compressed, a year of logs is about 1 GB. Deleting them would end the lead's later analyses, and the daily backup would first have to copy the logs, which it doesn't do today. I turned it down; we can come back to it if the compressed folder ever gets large.
>    Action: Nothing.
> 6. **Accept ADR 39 before approving the plan**: Pre-flight refuses the ticket while ADR 39 is still Proposed. Accept the ADR first, then approve the plan. Nothing else blocks the ticket.
>    Action: Accept ADR 39, then Approve.
> 7. **No mock-up**: Only one thing changes on a page: on the job page, the log path ends in .gz once the log is compressed. That is a wording change.
>    Action: Nothing.
>
> Proposals:
> - ADR 39: Bound the run logs under .softfield/var/runs/ (adr)
> - F325: compress old run logs (plan)
