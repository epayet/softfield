# Review: F344, each build now prunes its project's old Docker images and caps the build cache

- **Status:** done, signed off by the owner on 2026-12-05.

**Status:** reviewed, round 1. No blocking or should-fix findings, so it's ready for sign-off.

### 1. What changed
- After each app build (the Run button, or an update when main moves), the factory removes that project's untagged images and trims Docker's build cache to 10 GB. If a prune fails, it prints one line and the app stays up.
- The first build has already freed about 71 GB. The build cache went from 76 GB to 25 GB and the images from 121 GB to 102 GB, and 46 of travel-companion's untagged images are gone.
- `softfield look disk` now shows Docker's own space table under "Docker's space:". It shows nothing when Docker is missing.

### 2. How to test it yourself
1. On the dashboard, press Run on a project, or wait for main to move while its app is up.
2. When the build ends, run `softfield look disk`. The Build Cache line should stay near or below 25 GB and the Images total shouldn't grow.
3. In a terminal, run `docker image ls --filter dangling=true --filter label=com.docker.compose.project=<that project>`. It should list nothing.

### 3. Done when, as of now
- **Met:** after a build, that project's untagged images are pruned, and only that project's. The images on this machine went from 247 to 201, and nothing with another label or with a tag was touched (`test_a_prune_only_ever_takes_this_projects_dangling_images`, `test_the_runner_never_prunes_more_than_that`).
- **Met:** the build cache is trimmed with `--max-used-space 10GB` after every build, whether it worked or failed. Live, it went from 76.45 GB to 24.78 GB, of which 10.37 GB can be reclaimed. The rest is cache Docker counts as shared, which this prune doesn't remove.
- **Met:** `look disk` shows Docker's lines, so the space coming back can be seen.
- **Your check:** a week from now, `look disk` shows the Images and Build Cache lines holding steady instead of growing.

### 5. Decisions made along the way
- **When the prune flag can't be read, that build skips trimming the cache and says so, and the next build reads the flag again.** Guessing `--keep-storage` would fail on today's Docker, which lists only `--max-used-space`. *Lead, f344-01.*
- **D1's fallback (image ids before and after the build) wasn't built.** The live images carry the Compose project label, so filtering by label is enough. *Lead, f344-01.*

### 6. What next
- **Factory:**
  > Old untagged images without a Compose label still hold about 58 GB that the prune never reaches; have `softfield look disk` name how much of it is unlabelled, so I can decide whether to clear it once by hand.
  > Show Docker's space on the dashboard's disk view too, with how much each build's prune freed, so I can see the disk stay flat from my phone.

### 7. Left for later
- Volumes still hold 13 GB, 97% of it reclaimable. The plan left volumes alone on purpose, because they hold app data.

### 8. How the work went
- The ticket's first lead run was blocked as "changed nothing". The second run merged. The runner then stopped for a fresh process because `runner/` changed, as it should for protected code.
- The As built section recorded the real `docker system df` table before the change, and the tests use that table. This made the before-and-after check here a one-command read.

<!-- runner report -->
<!-- runner report -->
