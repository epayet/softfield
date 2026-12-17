# Review: F325, run logs stop filling the disk: old ones compressed, none deleted

- **Status:** in review, round 1 done; waiting for your sign-off.

### 1. What changed
- Each run now compresses the run log folders nobody has touched for 14 days, one file at a time. Nothing is deleted. `.softfield/var/runs/` went from 1.7 GB (1 Dec) to **712.6 MB** today, where it would have been about 2.1 GB.
- Old logs still read the same: the metrics rebuild (backfill) and the job page take `.gz` files, and a job page shows `….log.gz` once its log is compressed. `zcat` and `zgrep` read them from a terminal.

### 2. How to test it yourself
1. On the dashboard, open Jobs and pick a job from early November (job 1687, say). Under "Session ID and log paths", the log ends in `.log.gz`.
2. Open a job from the last few days: its log path has no `.gz`.
3. In the runner's log for a session start, look for one line: "compressed N old log file(s) in M run folder(s), freed X MB". It shows only when there was something to compress.

### 3. Done when, as of now
- **Met:** folders whose newest file is 14 days old or more have every plain file gzipped, file by file, with the original removed only after its `.gz` is written. The content reads back the same, and each file keeps its old date.
- **Met:** a folder with one recent file, the session's own folder, `.gz` files and `state.json` are left alone.
- **Met:** a file that can't be read or written is skipped and counted, and a failing compression never stops the session.
- **Met:** opening a session compresses and logs one line, and logs nothing when there was nothing to compress. Seen live: the first session on main brought the folder down to 712.6 MB.
- **Met:** a backfill of a run that has only `.gz` logs gives the same jobs and findings as from the plain logs (tested on the real m4 fixture).
- **Met:** the job page shows `….log.gz` when only the compressed log exists. Checked on job 1687.
- **Met:** the listed tests and all gates pass.

### 5. Decisions made along the way
- **Backfill records the `.gz` path for jobs it reads from a compressed folder.** That way the stored path is one that exists. The other option was to store the old plain name and rely on the job page's lookup. *Lead, f325-01.*
- **Compressed files keep their original date.** Folder age, and the job times backfill reads from the files, stay correct after compression. *Lead, f325-01.*
- **When a file exists both plain and as `.gz` (an interrupted pass), readers use the plain one.** *Lead, f325-01.*
- **The review-file reader takes `.gz` itself.** Backfill used to copy a compressed review file to a temporary folder before reading it. Checkpoint files can now be read compressed as well. *The review.*

### 6. What next
- **Factory:**
  > The disk check should warn me on the dashboard when `.softfield/var/runs/` passes 2 GB again despite the compression, so I hear about it before the disk fills.

### 8. How the work went
- One lead ticket, merged on the first attempt in an 8-minute session. The plan's measurement made the check after release a single command: 1.7 GB before, 712.6 MB after, recorded on the card.

<!-- runner report -->
<!-- /runner report -->
