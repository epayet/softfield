# F373: The review runs a project's end-to-end tests with the project's own command

The planning thread behind F373's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-08 14:54

> A new project's setup should make its end-to-end tests accept the review's --browser and e2e options (video-game-guide's first review stopped on it), or the review should only pass them when the project accepts them.

## The lead, 2026-12-08 15:01

> I've drafted one ticket so each project names its own end-to-end command; no mock-up, since nothing on screen changes.
>
> 1. **Why video-game-guide's review stopped**: The review runs the same line for every project: `uv run pytest -q -m e2e --browser chromium --browser webkit <folders>` (runner/loop.py, run_e2e). `--browser` comes from the pytest-playwright plugin, and `-m e2e` needs a registered marker. That line fits Coucou and was built into the runner. Video-game-guide's tests didn't take those flags, so its M1 review stopped at 08:12 today with "end-to-end tests fail on staging". Someone cleared it by hand at 14:55.
>    Action: Ticket f373-01 (point 2).
> 2. **A third option, not either of yours**: Fixing it at setup can't work: a new project's skeleton has no end-to-end tests yet. They arrive with a later card, so the setup has nothing to configure. Having the review guess what the project accepts would mean starting pytest once just to ask it, and that only covers `--browser`, not the marker. My recommendation: the project names its own end-to-end command in `.softfield/project.toml` (`[checks] e2e_command`), next to the folders it already names there. The review runs that command on those folders.
>    Action: Decisions D1 and D3 in the card; ticket f373-01.
> 3. **Projects already in the factory stay the same**: If a project has no `e2e_command`, the review keeps today's line. Coucou, and video-game-guide as it was fixed, run exactly as before. New projects get the plain `uv run pytest -q` written into their settings from the start, and add their own flags if their tests take them.
>    Action: Decision D2; nothing to do on the other projects.
> 4. **The next stop says which flag failed**: When the end-to-end tests fail, the error output the review saves (`e2e.txt`) will start with the exact command it ran. Whoever reads the next stop sees at once which flag the project refused, instead of only "end-to-end tests fail".
>    Action: Decision D4, in the same ticket.
> 5. **Fits F121's plan for other languages**: F121, Projects not on main or not Python, already plans to keep the lint and test commands as lists in project.toml. `e2e_command` uses the same shape, so F121 has one less hard-coded line to undo.
>    Action: Nothing: noted in the card's Decisions.
>
> Proposals:
> - F373: the end-to-end command comes from the project (plan)
