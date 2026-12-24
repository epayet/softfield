# Milestone F429: Restart the dashboard after a reinstall, on uv.lock's versions

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-24.

## Notes
dashboard died, i've been told to plant this: When a merge changes Softfield's dependencies, the runner reinstalls but the dashboard's main process keeps the old uvicorn in memory, and the next reload kills every page (24 December, after f204-07). After a reinstall, the runner should restart the dashboard's service when it is installed, and a failed restart must never stop the runner. The reinstall should also use the versions in uv.lock, not the newest ones.
