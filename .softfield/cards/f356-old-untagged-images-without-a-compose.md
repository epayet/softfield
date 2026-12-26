# Milestone F356: Look disk: split Docker's unused image space into three kinds

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F344 · **Edited:** yes
> Planted by the owner on 2026-12-05.

## Notes
Old untagged images without a Compose label still hold about 58 GB that the prune never reaches; have `softfield look disk` name how much of it is unlabelled, so I can decide whether to clear it once by hand. From F344's review. edit: result from commands: ➜  coaster-ranker git:(main) softfield look disk
/tmp, all of it                  0.6 MB, 94 files
  softfield-1000                 0.0 MB, 0 files
  pytest-of-manu                 0.0 MB, 0 files
  Chromium temp folders (3)      0.0 MB, 4 files
  Playwright folders             0.0 MB, 0 files
  tmp*.sqlite databases          0.0 MB, 0 files
/dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
the bench folder                 0.0 MB, 0 files
.softfield/var/runs/             78.2 MB, 230 files
the metrics database             16.7 MB, 1 files
its write-ahead log (-wal)       4.9 MB, 1 files
Docker's space:
  TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
  Images          201       5         102GB     58.12GB (56%)
  Containers      5         3         126B      0B (0%)
  Local Volumes   213       2         13.45GB   13.14GB (97%)
  Build Cache     619       0         24.78GB   10.41GB
deleted files still held open: 614, largest first
     12.7 MB  pid 7841  chrome
     12.3 MB  pid 8414  chrome
     10.2 MB  pid 7935  chrome
      8.7 MB  pid 7635  chrome
      8.3 MB  pid 8051  chrome
      6.0 MB  pid 8623  chrome
      6.0 MB  pid 8697  chrome
      5.1 MB  pid 8155  chrome
      4.0 MB  pid 7647  chrome
      3.5 MB  pid 8514  chrome
      2.5 MB  pid 8340  chrome
      2.4 MB  pid 8088  chrome
      2.4 MB  pid 5375  Xorg
      2.2 MB  pid 8322  chrome
      2.1 MB  pid 6657  lm-studio
      1.8 MB  pid 8454  chrome
      1.8 MB  pid 7450  chrome
      1.7 MB  pid 8536  chrome
      1.4 MB  pid 7204  chrome
      1.3 MB  pid 8480  chrome
  (and 594 more, 36.4 MB)
sda written since boot           12.9 GB in 1.3 hours, 232.9 GB a day
sr0 written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
sdb written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
sdc written since boot           0.0 GB in 1.3 hours, 0.0 GB a day -- ➜  travel-companion git:(main) softfield look disk
/tmp, all of it                  0.6 MB, 94 files
  softfield-1000                 0.0 MB, 0 files
  pytest-of-manu                 0.0 MB, 0 files
  Chromium temp folders (3)      0.0 MB, 4 files
  Playwright folders             0.0 MB, 0 files
  tmp*.sqlite databases          0.0 MB, 0 files
/dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
the bench folder                 0.0 MB, 0 files
.softfield/var/runs/             185.6 MB, 928 files
the metrics database             16.7 MB, 1 files
its write-ahead log (-wal)       4.9 MB, 1 files
Docker's space:
  TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
  Images          201       5         102GB     58.12GB (56%)
  Containers      5         3         126B      0B (0%)
  Local Volumes   213       2         13.45GB   13.14GB (97%)
  Build Cache     619       0         24.78GB   10.41GB
deleted files still held open: 660, largest first
     12.7 MB  pid 7841  chrome
     12.3 MB  pid 8414  chrome
     10.2 MB  pid 7935  chrome
      8.7 MB  pid 7635  chrome
      8.3 MB  pid 8051  chrome
      6.0 MB  pid 8623  chrome
      6.0 MB  pid 8697  chrome
      5.1 MB  pid 8155  chrome
      4.0 MB  pid 7647  chrome
      3.5 MB  pid 8514  chrome
      2.5 MB  pid 8340  chrome
      2.4 MB  pid 8088  chrome
      2.4 MB  pid 5375  Xorg
      2.2 MB  pid 8322  chrome
      1.8 MB  pid 8454  chrome
      1.8 MB  pid 7450  chrome
      1.7 MB  pid 8536  chrome
      1.4 MB  pid 7204  chrome
      1.3 MB  pid 8480  chrome
      1.2 MB  pid 8829  chrome
  (and 640 more, 37.1 MB)
sda written since boot           12.9 GB in 1.3 hours, 230.4 GB a day
sr0 written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
sdb written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
sdc written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
-- ➜  waifu-gallery git:(main) softfield look disk
/tmp, all of it                  0.6 MB, 94 files
  softfield-1000                 0.0 MB, 0 files
  pytest-of-manu                 0.0 MB, 0 files
  Chromium temp folders (3)      0.0 MB, 4 files
  Playwright folders             0.0 MB, 0 files
  tmp*.sqlite databases          0.0 MB, 0 files
/dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
the bench folder                 0.0 MB, 0 files
.softfield/var/runs/             3.4 MB, 33 files
the metrics database             16.7 MB, 1 files
its write-ahead log (-wal)       4.9 MB, 1 files
Docker's space:
  TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
  Images          201       5         102GB     58.12GB (56%)
  Containers      5         3         126B      0B (0%)
  Local Volumes   213       2         13.45GB   13.14GB (97%)
  Build Cache     619       0         24.78GB   10.41GB
deleted files still held open: 625, largest first
     12.7 MB  pid 7841  chrome
     12.3 MB  pid 8414  chrome
     10.2 MB  pid 7935  chrome
      8.7 MB  pid 7635  chrome
      8.3 MB  pid 8051  chrome
      6.0 MB  pid 8623  chrome
      6.0 MB  pid 8697  chrome
      5.1 MB  pid 8155  chrome
      4.0 MB  pid 7647  chrome
      3.5 MB  pid 8514  chrome
      2.5 MB  pid 8340  chrome
      2.4 MB  pid 8088  chrome
      2.4 MB  pid 5375  Xorg
      2.2 MB  pid 8322  chrome
      1.8 MB  pid 8454  chrome
      1.8 MB  pid 7450  chrome
      1.7 MB  pid 8536  chrome
      1.4 MB  pid 7204  chrome
      1.3 MB  pid 8480  chrome
      1.2 MB  pid 8829  chrome
  (and 605 more, 36.0 MB)
sda written since boot           12.9 GB in 1.4 hours, 228.9 GB a day
sr0 written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
sdb written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
sdc written since boot           0.0 GB in 1.4 hours, 0.0 GB a day -- ➜  wardrobe-teller git:(main) softfield look disk
/tmp, all of it                  0.6 MB, 94 files
  softfield-1000                 0.0 MB, 0 files
  pytest-of-manu                 0.0 MB, 0 files
  Chromium temp folders (3)      0.0 MB, 4 files
  Playwright folders             0.0 MB, 0 files
  tmp*.sqlite databases          0.0 MB, 0 files
/dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
the bench folder                 0.0 MB, 0 files
.softfield/var/runs/             11.8 MB, 70 files
the metrics database             16.7 MB, 1 files
its write-ahead log (-wal)       4.9 MB, 1 files
Docker's space:
  TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
  Images          201       5         102GB     58.12GB (56%)
  Containers      5         3         126B      0B (0%)
  Local Volumes   213       2         13.45GB   13.14GB (97%)
  Build Cache     619       0         24.78GB   10.41GB
deleted files still held open: 629, largest first
     12.7 MB  pid 7841  chrome
     12.3 MB  pid 8414  chrome
     10.2 MB  pid 7935  chrome
      8.7 MB  pid 7635  chrome
      8.3 MB  pid 8051  chrome
      6.0 MB  pid 8623  chrome
      6.0 MB  pid 8697  chrome
      5.1 MB  pid 8155  chrome
      4.0 MB  pid 7647  chrome
      3.5 MB  pid 8514  chrome
      2.5 MB  pid 8340  chrome
      2.4 MB  pid 8088  chrome
      2.4 MB  pid 5375  Xorg
      2.2 MB  pid 8322  chrome
      2.1 MB  pid 6657  lm-studio
      1.8 MB  pid 8454  chrome
      1.8 MB  pid 7450  chrome
      1.7 MB  pid 8536  chrome
      1.4 MB  pid 7204  chrome
      1.3 MB  pid 8480  chrome
  (and 609 more, 37.5 MB)
sda written since boot           12.9 GB in 1.4 hours, 228.1 GB a day
sr0 written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
sdb written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
sdc written since boot           0.0 GB in 1.4 hours, 0.0 GB a day -- the review suggested to post

### From F365: I've been suggested to plant this: softfield look disk:… (merged by the lead on 2026-12-08)
I've been suggested to plant this: softfield look disk: say which of Docker's 211 unused volumes are anonymous leftovers and which are named (could be an app's data), so I can clear the leftovers once.

## Plan (lead, 2026-12-07)
- **What the 58 GB is:** the Images line's RECLAIMABLE is Docker's sum for every image no container uses, tagged or not, not only the untagged ones. 201 images, 5 in use: the rest mixes untagged images with a Compose label (the next build of their project prunes them, F344 D1), untagged images with no label (only a hand can clear them), and tagged images nothing runs (base images, old tools, and a stopped app's own image, which its next Run would otherwise rebuild).
- **The change:** `softfield look disk` adds, under Docker's table, one line for each of those three kinds: how many images and the space removing them would free, with the command that clears it by hand. Read-only: nothing is pruned.
- **Machine-wide:** Docker's lines are the same in every project, as the four runs in the notes show; one run anywhere is enough.
- **Volumes too (from F365, merged here 2026-12-08):** the same read also sorts Docker's unused volumes into anonymous leftovers and named ones that could hold an app's data (D5).
- Ticket: `f356-01-unused-images-by-kind` (lead: `runner/` is protected).
- No mock-up: nothing on a page changes, only the terminal's text.

## Decisions
- **D1: `stacks.unused_images() -> list[str]`**, beside `docker_space`, through `_docker` (`stacks` stays the only module that runs Docker); `[]` when Docker is missing or fails. `look.disk` prints its lines right after Docker's table.
- **D2: three kinds, of images no container uses** (stopped containers count as using): `untagged, with a Compose label`, `untagged, no Compose label`, `tagged, not in use`. A line each, in that order, even at 0: `  <kind:32> <count> images, <size> GB at least  <hint>`. Hints: `the next build of its project prunes them`; `by hand: docker image prune`; `by hand, one by one: docker image rm <name>` (never `prune -a`: it would take a stopped app's own image too).
- **D3: the size is each image's unique size** (what removing it alone frees, Docker's UNIQUE SIZE), summed per kind, hence "at least": layers shared only between images of one kind are counted in none. The ticket chooses the calls (`docker system df -v`, `docker image ls`, `docker image inspect` for the label) after trying them, and writes which in "## As built".
- **D4: read-only.** No prune, no `rm`: `test_the_runner_never_prunes_more_than_that` keeps holding.
- **D5 (replan 2026-12-08, from F365): volumes too, in the same function**, renamed `stacks.unused_space() -> list[str]` (images' three lines, then two for volumes), from the same `docker system df -v` read where it can. Volumes no container uses (LINKS 0), two kinds:
  - `anonymous, not in use`: name is 64 hex characters or the volume carries `com.docker.volume.anonymous`. Hint: `by hand: docker volume prune` when every one of them carries that label; otherwise say how many `docker volume prune` would take (labelled) and that the rest go only by `docker volume rm <name>` (Docker before 23 didn't label them, and `prune -a` would take named volumes too).
  - `named, not in use`: hint `could be an app's data: check before docker volume rm <name>`, then the five largest, a line each, indented: name, size, and its `com.docker.compose.project` label when there is one.
  Never `docker volume prune -a` anywhere, not even as a hint.
- **Why the volumes built up:** not the factory today. Its stacks only run `up --build` and `stop` (`runner/stacks.py`), which keep a service's volumes on the recreated container, and the apps keep their data in a folder (`APP_DATA`). The count was 213 on 2026-12-03 (F344's As built) and 213 on 2026-12-05: older work left them, nothing adds to them now.
- **Builds on** `stacks._docker`, `stacks.docker_space` and F175's `look disk`; adds one function and makes nothing removable.
