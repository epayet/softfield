---
id: f356-01-unused-images-by-kind
milestone: f356-old-untagged-images-without-a-compose
agent: lead
difficulty: 2
depends_on: []
commands: [docker system df, docker image ls, docker image inspect, docker version]
files:
  - runner/stacks.py
  - runner/look.py
  - .softfield/cards/f356-old-untagged-images-without-a-compose.md
tests:
  - tests/runner/test_stacks.py
  - tests/runner/test_look.py
---

### Goal
`softfield look disk` says how much of Docker's reclaimable image space is untagged with a Compose label, untagged without one, and tagged but unused, so the owner can decide whether to clear the unlabelled part once by hand.

### Context
Read the Plan and D1 to D4 in `.softfield/cards/f356-old-untagged-images-without-a-compose.md`, then `_docker`, `_tidy` and `docker_space` in `runner/stacks.py`, `disk` in `runner/look.py`, and their tests (`test_docker_space_*` in `tests/runner/test_stacks.py`).
- Test first, with `_docker` replaced as the existing tests do: no test runs Docker.
- Docker on this machine is information, not a condition: this job may run only the read-only commands in `commands:` above. Try them first (`docker system df -v`, its `--format` options on this Docker, `docker image inspect --format` for the `com.docker.compose.project` label) and pick the fewest calls that give each unused image's unique size, tag and label. If one is refused or fails, build from Docker's documented output and say so in the card doc.
- Under "## As built", write the calls chosen and the three lines this machine printed.

### Done when
- `stacks.unused_images()` returns the three lines of D2, in that order, even when a kind has no image; `[]` when `_docker` fails or raises `OSError`
- an image used by a container, running or stopped, is in no line; sizes are summed unique sizes, written in GB with one decimal
- `softfield look disk` prints them right after Docker's table, and nothing when Docker is missing
- nothing in `runner/` prunes or removes an image (`test_the_runner_never_prunes_more_than_that` still passes)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
