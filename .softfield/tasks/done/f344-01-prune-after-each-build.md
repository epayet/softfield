---
id: f344-01-prune-after-each-build
milestone: f344-softfield-fills-the-disk-every-up
agent: lead
difficulty: 3
depends_on: [f284-01-start-in-the-background]
commands: [docker image ls, docker builder prune --help, docker system df, docker version]
files:
  - runner/stacks.py
  - runner/look.py
  - .softfield/cards/f344-softfield-fills-the-disk-every-up.md
tests:
  - tests/runner/test_stacks.py
  - tests/runner/test_look.py
---

### Goal
A project's app build no longer fills the disk: after each `up --build`, that project's old untagged images go and Docker's build cache is trimmed to a limit, and `softfield look disk` shows Docker's space.

### Context
Read the Plan and D1 to D4 in `.softfield/cards/f344-softfield-fills-the-disk-every-up.md`, then `_docker`, `_compose`, `_locked`, `start`, `begin` and `follow_main` in `runner/stacks.py` (as rewritten by f284-01: the build may run in a child started by `begin`; prune where the build ends, still under the lock), and `disk` in `runner/look.py`.
- Test first, with `_docker` replaced as the existing tests in `tests/runner/test_stacks.py` do: no test runs Docker.
- Docker on this machine is information, not a condition: this job may run only the read-only commands in `commands:` above. Try them first: `docker image ls --filter dangling=true --filter label=com.docker.compose.project=<project>` for a project with a `[run]` (is the label on its old images?), `docker builder prune --help` (which of `--max-used-space` and `--keep-storage` it lists) and `docker system df`. If one is refused or fails, don't stop: build D1 by label and D2 with the flag chosen at run time from `docker builder prune --help` through `_docker` (read once, cached; `--keep-storage` when `--max-used-space` isn't listed), and write in the card doc under "## As built" which checks couldn't run, for the review to do.
- Under "## As built", write what the checks said (the label there or not, the flag, `docker system df`'s lines before the change). If the label isn't on the old images, build D1's fallback instead and say so there.

### Done when
- after a successful `up --build` in `start` and in `follow_main`, `_docker` is called with the image prune filtered on the project's label and with the builder prune at `BUILD_CACHE_LIMIT`, in that order, while the lock is held
- a failed build still prunes; a prune that fails leaves the start or the update's result as it was and prints one line
- no `-a`, no `-f` on `image rm`, and no `docker system prune` anywhere in `runner/`
- `stacks.docker_space()` returns plain lines from `docker system df`, and `[]` when `_docker` fails; `softfield look disk` prints them
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
