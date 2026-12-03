# Milestone F344: Prune each project's old Docker images and cap the build cache after a build

> **State:** ready · **Area:** factory · **Fast lane:** yes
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
