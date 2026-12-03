# Milestone F344: Prune each project's old Docker images and cap the build cache after a build

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-03.

## Notes
Softfield fills the disk: every up --build in stacks.py leaves the old image untagged and grows Docker's build cache (58 GB of cache and about 67 GB of untagged images since November), so after each build prune that project's untagged images and keep the build cache under a limit.
