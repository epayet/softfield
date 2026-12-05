# Milestone F344: Prune each project's old Docker images and cap the build cache after a build

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-05. Base: git tag `f344-softfield-fills-the-disk-every-up-start`. Report: [`.softfield/reviews/f344-softfield-fills-the-disk-every-up.md`](../reviews/f344-softfield-fills-the-disk-every-up.md).
> Planted by the owner on 2026-12-03.

## Notes
Softfield fills the disk: every up --build in stacks.py leaves the old image untagged and grows Docker's build cache (58 GB of cache and about 67 GB of untagged images since November), so after each build prune that project's untagged images and keep the build cache under a limit.

## Plan (lead, 2026-12-03)
- **Where the space goes:** `runner/stacks.py` runs `docker compose -p <project> up -d --build` in two places, `start` (the Run button) and `follow_main` (each time main moves while the app is up). Each build tags the new image `<project>-<service>` and leaves the previous one untagged (dangling), and BuildKit keeps every layer it made in its cache. Nothing in the factory ever removes either; F305 named this writer but measured writes, not space kept.
- **The fix:** after every build attempt, still under the project's lock, prune that project's dangling images and trim the build cache down to a limit. A prune that fails is printed, never raised: the app is up, a full disk later is the lesser harm.
- **The first build after this lands frees what is there now** (the 67 GB of old images, the cache down to the limit): no separate clean-up step.
- **Measured before and after:** `softfield look disk` gains Docker's lines (images, of which dangling, and build cache), so the review shows the space came back.
- Ticket: `f344-01-prune-after-each-build` (lead: `runner/` is protected). It waits for `f284-01-start-in-the-background` (F284, Run and Stop answer at once), which rewrites `start` and `follow_main` in the same file.
- No mock-up: nothing on a page changes.

## Decisions
- **D1: images, this project's only.** `docker image prune -f --filter label=com.docker.compose.project=<project>` (dangling only, its default): Compose labels the images it builds with the project, so another project's images and the owner's own are never touched. Images a container still uses are never removed by a prune. If the machine's dangling images turn out not to carry the label, the ticket falls back to: the image ids of `docker compose images` before the build, `docker image rm` (never `-f`) of those no service uses after it, and logs which it used in "## As built".
- **D2: build cache, machine-wide, kept under `BUILD_CACHE_LIMIT = "10GB"`** (a constant beside `DOCKER_TIMEOUT` in `runner/stacks.py`, not a setting): `docker builder prune -f` with `--max-used-space` or, on a Docker too old for it, `--keep-storage`, whichever the installed `docker builder prune --help` lists (read once, cached). BuildKit's cache isn't per project, so this also trims the owner's other builds' cache; it drops the least recently used first, so the layers a project's next build needs stay.
- **D3: when.** After every `up --build` in `start` and `follow_main`, success or failure (a failed build leaves cache too), inside `_locked`, through `_docker` like every other call. One helper, `_tidy(stack)`, does both D1 and D2 and returns nothing.
- **D4: `softfield look disk` reads Docker through `stacks`** (the only module that runs Docker): `stacks.docker_space() -> list[str]`, plain lines from `docker system df` (images in all, reclaimable, build cache), empty when Docker is missing or fails.
- **Builds on** `_docker` and `_locked` in `runner/stacks.py` and F175's `look disk`; adds one constant and one helper, and makes nothing removable.

## As built
`f344-01-prune-after-each-build`, 2026-12-03. All the read-only checks ran (Docker Engine 29.1.5).

- **The label is there**, so D1 works by label and the fallback isn't built. `docker image ls --filter dangling=true --filter label=com.docker.compose.project=travel-companion` listed 46 untagged images of about 675 MB each (they share layers, so the sizes don't add up). `coaster-ranker`, `waifu-gallery`, `wardrobe-teller` and `duck-ascii-test` had none.
- **The flag:** `docker builder prune --help` (it prints `docker buildx prune`'s) lists `--max-used-space` and not `--keep-storage`. It is still chosen at run time and read once a process (`stacks._cache_flag`); when the help can't be read, the cache isn't trimmed that time, a line says so, and the next build reads it again.
- **`docker system df` before the change:**

      TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
      Images          247       4         121.4GB   58.05GB (47%)
      Containers      4         3         126B      0B (0%)
      Local Volumes   213       2         13.45GB   13.14GB (97%)
      Build Cache     1067      0         76.45GB   42.65GB

- **`softfield look disk`** shows those lines under "Docker's space:", and nothing when Docker is missing or fails.
- **What stays, for the review to expect:** a build prunes its own project's untagged images only. Untagged images with no Compose label (most of the years-old ones), or another project's label, stay, as do tagged images and volumes. So not all of the Images line's reclaimable space comes back.
- **For the review to check** after the first build of `travel-companion`: its untagged images are gone, and the Build Cache line is down towards 10 GB. No prune was run by this job.
