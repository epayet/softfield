---
id: f356-01-unused-images-by-kind
milestone: f356-old-untagged-images-without-a-compose
agent: lead
difficulty: 2
depends_on: []
commands: [docker system df, docker image ls, docker image inspect, docker volume ls, docker volume inspect, docker version]
files:
  - runner/stacks.py
  - runner/look.py
  - .softfield/cards/f356-old-untagged-images-without-a-compose.md
tests:
  - tests/runner/test_stacks.py
  - tests/runner/test_look.py
---

### Goal
`softfield look disk` sorts Docker's unused space by kind: images untagged with a Compose label, untagged without one, and tagged but unused; volumes anonymous and named. The owner can then decide what to clear once by hand.

### Context
Read the Plan and D1 to D5 in `.softfield/cards/f356-old-untagged-images-without-a-compose.md`, then `_docker`, `_tidy` and `docker_space` in `runner/stacks.py`, `disk` in `runner/look.py`, and their tests (`test_docker_space_*` in `tests/runner/test_stacks.py`).
- Test first, with `_docker` replaced as the existing tests do: no test runs Docker.
- Docker on this machine is information, not a condition: this job may run only the read-only commands in `commands:` above. Try them first (`docker system df -v`, its `--format` options on this Docker, `docker image inspect --format` for the `com.docker.compose.project` label, `docker volume ls --filter label=com.docker.volume.anonymous`) and pick the fewest calls that give each unused image's unique size, tag and label, and each unused volume's size, name and labels. If one is refused or fails, build from Docker's documented output and say so in the card doc.
- Under "## As built", write the calls chosen and the lines this machine printed.

### Done when
- `stacks.unused_space()` returns D2's three image lines then D5's volume lines, in that order, even when a kind has none; `[]` when `_docker` fails or raises `OSError`
- an image or volume used by a container, running or stopped, is in no line; image sizes are summed unique sizes, all sizes in GB with one decimal
- the anonymous-volume hint says how many `docker volume prune` would take when not all of them carry `com.docker.volume.anonymous`; the named line lists at most the five largest, with their Compose project when labelled
- `softfield look disk` prints them right after Docker's table, and nothing when Docker is missing
- nothing in `runner/` prunes or removes an image or a volume, and no `volume prune -a` appears even in text (`test_the_runner_never_prunes_more_than_that` extended to volumes)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
