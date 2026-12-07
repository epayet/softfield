# Milestone F356: Look disk: split Docker's unused image space into three kinds

> **State:** idea · **Area:** factory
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
