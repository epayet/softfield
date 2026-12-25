# F429: Restart the dashboard after a reinstall, on uv.lock's versions

The planning thread behind F429's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 11:57

> dashboard died, i've been told to plant this: When a merge changes Softfield's dependencies, the runner reinstalls but the dashboard's main process keeps the old uvicorn in memory, and the next reload kills every page (24 December, after f204-07). After a reinstall, the runner should restart the dashboard's service when it is installed, and a failed restart must never stop the runner. The reinstall should also use the versions in uv.lock, not the newest ones.

## The lead, 2026-12-24 12:33

> The code agrees with the note, so I drafted a plan with one ticket that fixes both halves.
>
> 1. **What went wrong**: f204-07 changed four packaging lines in pyproject.toml and no dependency. Any change to that file makes the runner reinstall Softfield, and the reinstall ignores uv.lock, so it can take newer releases, uvicorn's included. The dashboard's main process was still the old uvicorn, and it broke when it started a page process on the new one. I couldn't read the service's log from here, so this is your note's cause checked against the code, not against the crash itself.
>    Action: One ticket, f429-01, fixes the versions and the restart together.
> 2. **The versions come from uv.lock**: uv's install command has no option to follow a lock file, but it accepts a list of versions, and uv can write that list from uv.lock (https://docs.astral.sh/uv/reference/cli/#uv-tool-install and https://docs.astral.sh/uv/reference/cli/#uv-export). If the list can't be written, nothing is installed and the runner's log says so. I haven't tried the two commands together.
>    Action: In f429-01.
> 3. **When the dashboard restarts**: It restarts only after a reinstall that worked, and only when the service is installed and running. If you stopped the service, it stays stopped. If the reinstall fails, the dashboard is left alone. Pages are away for a few seconds, only after a merge that touches pyproject.toml or uv.lock. A dashboard you started by hand in a terminal isn't restarted.
>    Action: In f429-01.
> 4. **Nothing here can stop the runner**: A failed restart is one line in the log and the runner goes on. I found the same gap in today's reinstall: if the uv command were missing, the runner would stop. The ticket closes that too.
>    Action: In f429-01.
> 5. **Place it near the top of the board**: Until this is in, the next merge that touches pyproject.toml or uv.lock can kill the dashboard again. No ready ticket names either file, so it isn't urgent today, but the fix is small (difficulty 3; lead tickets of that size have cost about $0.56).
>    Action: Put the card near the top of the board.
>
> Proposals:
> - Restart the dashboard after a reinstall, on uv.lock's versions (plan)
