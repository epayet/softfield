# F356: Look disk: split Docker's unused image space into three kinds

The planning thread behind F356's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-05 15:43

> Old untagged images without a Compose label still hold about 58 GB that the prune never reaches; have `softfield look disk` name how much of it is unlabelled, so I can decide whether to clear it once by hand. From F344's review. edit: result from commands: ➜  coaster-ranker git:(main) softfield look disk
> /tmp, all of it                  0.6 MB, 94 files
>   softfield-1000                 0.0 MB, 0 files
>   pytest-of-manu                 0.0 MB, 0 files
>   Chromium temp folders (3)      0.0 MB, 4 files
>   Playwright folders             0.0 MB, 0 files
>   tmp*.sqlite databases          0.0 MB, 0 files
> /dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
> the bench folder                 0.0 MB, 0 files
> .softfield/var/runs/             78.2 MB, 230 files
> the metrics database             16.7 MB, 1 files
> its write-ahead log (-wal)       4.9 MB, 1 files
> Docker's space:
>   TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
>   Images          201       5         102GB     58.12GB (56%)
>   Containers      5         3         126B      0B (0%)
>   Local Volumes   213       2         13.45GB   13.14GB (97%)
>   Build Cache     619       0         24.78GB   10.41GB
> deleted files still held open: 614, largest first
>      12.7 MB  pid 7841  chrome
>      12.3 MB  pid 8414  chrome
>      10.2 MB  pid 7935  chrome
>       8.7 MB  pid 7635  chrome
>       8.3 MB  pid 8051  chrome
>       6.0 MB  pid 8623  chrome
>       6.0 MB  pid 8697  chrome
>       5.1 MB  pid 8155  chrome
>       4.0 MB  pid 7647  chrome
>       3.5 MB  pid 8514  chrome
>       2.5 MB  pid 8340  chrome
>       2.4 MB  pid 8088  chrome
>       2.4 MB  pid 5375  Xorg
>       2.2 MB  pid 8322  chrome
>       2.1 MB  pid 6657  lm-studio
>       1.8 MB  pid 8454  chrome
>       1.8 MB  pid 7450  chrome
>       1.7 MB  pid 8536  chrome
>       1.4 MB  pid 7204  chrome
>       1.3 MB  pid 8480  chrome
>   (and 594 more, 36.4 MB)
> sda written since boot           12.9 GB in 1.3 hours, 232.9 GB a day
> sr0 written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
> sdb written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
> sdc written since boot           0.0 GB in 1.3 hours, 0.0 GB a day -- ➜  travel-companion git:(main) softfield look disk
> /tmp, all of it                  0.6 MB, 94 files
>   softfield-1000                 0.0 MB, 0 files
>   pytest-of-manu                 0.0 MB, 0 files
>   Chromium temp folders (3)      0.0 MB, 4 files
>   Playwright folders             0.0 MB, 0 files
>   tmp*.sqlite databases          0.0 MB, 0 files
> /dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
> the bench folder                 0.0 MB, 0 files
> .softfield/var/runs/             185.6 MB, 928 files
> the metrics database             16.7 MB, 1 files
> its write-ahead log (-wal)       4.9 MB, 1 files
> Docker's space:
>   TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
>   Images          201       5         102GB     58.12GB (56%)
>   Containers      5         3         126B      0B (0%)
>   Local Volumes   213       2         13.45GB   13.14GB (97%)
>   Build Cache     619       0         24.78GB   10.41GB
> deleted files still held open: 660, largest first
>      12.7 MB  pid 7841  chrome
>      12.3 MB  pid 8414  chrome
>      10.2 MB  pid 7935  chrome
>       8.7 MB  pid 7635  chrome
>       8.3 MB  pid 8051  chrome
>       6.0 MB  pid 8623  chrome
>       6.0 MB  pid 8697  chrome
>       5.1 MB  pid 8155  chrome
>       4.0 MB  pid 7647  chrome
>       3.5 MB  pid 8514  chrome
>       2.5 MB  pid 8340  chrome
>       2.4 MB  pid 8088  chrome
>       2.4 MB  pid 5375  Xorg
>       2.2 MB  pid 8322  chrome
>       1.8 MB  pid 8454  chrome
>       1.8 MB  pid 7450  chrome
>       1.7 MB  pid 8536  chrome
>       1.4 MB  pid 7204  chrome
>       1.3 MB  pid 8480  chrome
>       1.2 MB  pid 8829  chrome
>   (and 640 more, 37.1 MB)
> sda written since boot           12.9 GB in 1.3 hours, 230.4 GB a day
> sr0 written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
> sdb written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
> sdc written since boot           0.0 GB in 1.3 hours, 0.0 GB a day
> -- ➜  waifu-gallery git:(main) softfield look disk
> /tmp, all of it                  0.6 MB, 94 files
>   softfield-1000                 0.0 MB, 0 files
>   pytest-of-manu                 0.0 MB, 0 files
>   Chromium temp folders (3)      0.0 MB, 4 files
>   Playwright folders             0.0 MB, 0 files
>   tmp*.sqlite databases          0.0 MB, 0 files
> /dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
> the bench folder                 0.0 MB, 0 files
> .softfield/var/runs/             3.4 MB, 33 files
> the metrics database             16.7 MB, 1 files
> its write-ahead log (-wal)       4.9 MB, 1 files
> Docker's space:
>   TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
>   Images          201       5         102GB     58.12GB (56%)
>   Containers      5         3         126B      0B (0%)
>   Local Volumes   213       2         13.45GB   13.14GB (97%)
>   Build Cache     619       0         24.78GB   10.41GB
> deleted files still held open: 625, largest first
>      12.7 MB  pid 7841  chrome
>      12.3 MB  pid 8414  chrome
>      10.2 MB  pid 7935  chrome
>       8.7 MB  pid 7635  chrome
>       8.3 MB  pid 8051  chrome
>       6.0 MB  pid 8623  chrome
>       6.0 MB  pid 8697  chrome
>       5.1 MB  pid 8155  chrome
>       4.0 MB  pid 7647  chrome
>       3.5 MB  pid 8514  chrome
>       2.5 MB  pid 8340  chrome
>       2.4 MB  pid 8088  chrome
>       2.4 MB  pid 5375  Xorg
>       2.2 MB  pid 8322  chrome
>       1.8 MB  pid 8454  chrome
>       1.8 MB  pid 7450  chrome
>       1.7 MB  pid 8536  chrome
>       1.4 MB  pid 7204  chrome
>       1.3 MB  pid 8480  chrome
>       1.2 MB  pid 8829  chrome
>   (and 605 more, 36.0 MB)
> sda written since boot           12.9 GB in 1.4 hours, 228.9 GB a day
> sr0 written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
> sdb written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
> sdc written since boot           0.0 GB in 1.4 hours, 0.0 GB a day -- ➜  wardrobe-teller git:(main) softfield look disk
> /tmp, all of it                  0.6 MB, 94 files
>   softfield-1000                 0.0 MB, 0 files
>   pytest-of-manu                 0.0 MB, 0 files
>   Chromium temp folders (3)      0.0 MB, 4 files
>   Playwright folders             0.0 MB, 0 files
>   tmp*.sqlite databases          0.0 MB, 0 files
> /dev/shm/softfield-1000 (memory) 5.6 MB, 1 files
> the bench folder                 0.0 MB, 0 files
> .softfield/var/runs/             11.8 MB, 70 files
> the metrics database             16.7 MB, 1 files
> its write-ahead log (-wal)       4.9 MB, 1 files
> Docker's space:
>   TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
>   Images          201       5         102GB     58.12GB (56%)
>   Containers      5         3         126B      0B (0%)
>   Local Volumes   213       2         13.45GB   13.14GB (97%)
>   Build Cache     619       0         24.78GB   10.41GB
> deleted files still held open: 629, largest first
>      12.7 MB  pid 7841  chrome
>      12.3 MB  pid 8414  chrome
>      10.2 MB  pid 7935  chrome
>       8.7 MB  pid 7635  chrome
>       8.3 MB  pid 8051  chrome
>       6.0 MB  pid 8623  chrome
>       6.0 MB  pid 8697  chrome
>       5.1 MB  pid 8155  chrome
>       4.0 MB  pid 7647  chrome
>       3.5 MB  pid 8514  chrome
>       2.5 MB  pid 8340  chrome
>       2.4 MB  pid 8088  chrome
>       2.4 MB  pid 5375  Xorg
>       2.2 MB  pid 8322  chrome
>       2.1 MB  pid 6657  lm-studio
>       1.8 MB  pid 8454  chrome
>       1.8 MB  pid 7450  chrome
>       1.7 MB  pid 8536  chrome
>       1.4 MB  pid 7204  chrome
>       1.3 MB  pid 8480  chrome
>   (and 609 more, 37.5 MB)
> sda written since boot           12.9 GB in 1.4 hours, 228.1 GB a day
> sr0 written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
> sdb written since boot           0.0 GB in 1.4 hours, 0.0 GB a day
> sdc written since boot           0.0 GB in 1.4 hours, 0.0 GB a day -- the review suggested to post

## The lead, 2026-12-07 20:33

> I've drafted one lead ticket that splits Docker's unused images into three kinds in `softfield look disk`. The 58 GB probably isn't all unlabelled untagged images.
>
> 1. **The 58 GB isn't only untagged images**: Docker's "reclaimable" figure covers every image that no container uses, whether it has a tag or not. 196 of your 201 images are unused. F344's notes (As built) found that only travel-companion had labelled untagged images, and its build already removed those. So the 58 GB is likely a mix of three things: untagged images with no Compose label, tagged images nothing runs (base images, old tools), and a stopped app's own image. Clearing that last kind is a bad trade: the app's next Run would have to rebuild it. Splitting the space by kind is the right fix: a single "unlabelled" number would hide where most of the space is.
>    Action: D2: three lines under Docker's table, one per kind, each with its image count, the space it would free, and how to clear it.
> 2. **If you don't want to wait for the ticket**: `docker system df -v` already lists every image with its unique size and how many containers use it. `docker image prune` (without -a) removes only untagged images that no container uses, labelled or not, so it's the safe one-time clear-up. Don't run `docker image prune -a`: it also deletes a stopped app's image.
>    Action: Nothing. The ticket prints these same commands beside each line.
> 3. **Docker volumes may be worth a look too (outside this card's scope)**: Your output shows 213 volumes, only 2 in use, with 13 GB reclaimable. That's probably leftovers from old containers and test runs. F344 never touched volumes, and neither does this card. To keep the card small, I've left volumes out. A volume can hold an app's data, so clearing them needs a design of its own. Text to plant: "softfield look disk: say which of Docker's 211 unused volumes are anonymous leftovers and which are named (could be an app's data), so I can clear the leftovers once."
>    Action: Plant it if you want it.
> 4. **One run is enough**: The Docker lines are for the whole machine, so they're the same in every project, as your four runs show. Only the .softfield/var/runs/ line differs from project to project.
>    Action: Nothing.
> 5. **No mock-up**: Only the terminal output of `softfield look disk` changes. No page changes.
>    Action: Nothing.
>
> Proposals:
> - Look disk: split Docker's unused image space into three kinds (plan)

## The lead, 2026-12-07 23:28

> Approved by the owner on 2026-12-07: approved plan/f356: queued f356-01-unused-images-by-kind; F356 goes last on the board

## The lead, 2026-12-08 01:37

> Merged F365 here: I've been suggested to plant this: softfield look disk:…

## The owner, 2026-12-08 01:37

> From F365, merged here:
> I've been suggested to plant this: softfield look disk: say which of Docker's 211 unused volumes are anonymous leftovers and which are named (could be an app's data), so I can clear the leftovers once.

## The lead, 2026-12-08 01:38

> F356's only ticket, f356-01, already passed the volume lines it needs, so I extended it to cover volumes (a replan) rather than add a second ticket. It passes the ticket check.
>
> 1. **Volumes join the same ticket**: F365's ask (sort Docker's unused volumes into anonymous leftovers and named ones) reads the same `docker system df -v` call that f356-01 already uses for images. So the same ticket does both. The new function is called `stacks.unused_space()`. It prints the three image lines, then two volume lines. It still only reads and never removes anything.
>    Action: D5 in the card doc; f356-01 reworked through the replan below.
> 2. **The factory isn't what's adding volumes**: The factory only runs `up --build` and `stop` on an app (runner/stacks.py). Both keep a service's volumes when the container is recreated. The apps keep their data in a folder (APP_DATA), not in a volume. The count was 213 on 2026-12-03 (F344's As built) and still 213 in your runs on 2026-12-05. So older work left these volumes, and nothing is adding to them now.
>    Action: Nothing to fix in the factory. The card doc records this.
> 3. **`docker volume prune` may not clear them all**: Since Docker 23, `docker volume prune` only removes volumes Docker has marked as anonymous. Volumes made by older versions have no such mark, so a plain prune skips them. `prune -a` would remove them, but it would also remove named volumes, which could hold an app's data. So the anonymous line says how many volumes a plain prune would take, and that the rest can only be removed one by one with `docker volume rm`. The named line lists the five largest named volumes with their Compose project, so you can tell which belong to an app before deleting anything.
>    Action: In D5 and in the ticket's Done when. `volume prune -a` doesn't appear anywhere, not even as a hint.
> 4. **Pause the factory before you approve**: f356-01 is in the ready queue, far down the order, so it won't start soon. Still, pausing from the top bar before you approve is the safe way: approving the replan lifts the pause.
>    Action: Pause, then Approve.
>
> Proposals:
> - Look disk: sort unused images and volumes by kind (replan)
