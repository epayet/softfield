---
id: f344-01-prune-after-each-build
milestone: f344-softfield-fills-the-disk-every-up
agent: lead
difficulty: 3
depends_on: [f284-01-start-in-the-background]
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
Read the Plan and D1 to D4 in `.softfield/cards/f344-softfield-fills-the-disk-every-up.md`, then `_docker`, `_compose`, `_locked`, `start` and `follow_main` in `runner/stacks.py` (as rewritten by f284-01: the build may now run in a child started by `begin`; prune where the build ends, still under the lock), and `disk` in `runner/look.py`.
- Test first, with `_docker` replaced as the existing tests in `tests/runner/test_stacks.py` do: no test runs Docker.
- Before writing D1, run `docker image ls --filter dangling=true --filter label=com.docker.compose.project=<project>` for a project with a `[run]` on this machine (read-only) to confirm the label is on its old images; if not, build D1's fallback and say so in the card doc under "## As built".
- Read `docker builder prune --help` on this machine for D2's flag; record which one it has under "## As built".
- Under "## As built", also write `softfield look disk`'s Docker lines before your change (from `docker system df`) and, if a build ran during the ticket, after it.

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
