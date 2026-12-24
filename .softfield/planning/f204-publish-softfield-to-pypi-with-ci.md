# F204: A friend can install Softfield and use it on any project

The planning thread behind F204's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-23 23:59

> These notes might slightly outdated but generally I want to be able to get my friend to install aoftfield in his computer. The includes a good reqdme, any type of project and a simple commans to install with easiness to configure. What are the steps to get there

## The lead, 2026-12-24 00:04

> The plan has eight new tickets. Most of the road (any language, the README) was already planned on other cards; what's missing is everything a second computer needs.
>
> 1. **The steps to get there**: 1. Any type of project: F121, Projects on any main branch, in any language. Six tickets, approved in October, still near the back of the queue. 2. A good README: F255, A README that welcomes people who want to use or work on Softfield, and F332, A one-page "What Softfield is", and a README that opens with it. One ticket each, ready. 3. A second computer: one command to configure it, any local model or none, and a proof that a clean install works. Nobody had planned this, so it is this card's work. 4. Your friend installs it from the README alone. That is the sign-off.
>    Action: Eight tickets on this card, waiting on the ones above where they need them.
> 2. **What your friend would type**: `uv tool install git+https://github.com/epayet/softfield`, then `softfield setup`, then `softfield init` in a project's folder. Setup checks what is installed (git, uv, Claude and its login) and asks at most three things: who develops, whose opinions to start from, and where backups go. It never overwrites settings that exist.
>    Action: Tickets f204-03, the setup command, and f204-08, the README's install part.
> 3. **Today it would fail at the first project**: Softfield can't load any project without a machine settings file. Nothing creates that file, and the only example isn't in the installed package. The local model's name is also fixed to your Qwen, so another model wouldn't work.
>    Action: Tickets f204-01, any local model, and f204-03, the setup command.
> 4. **Without a local model, tickets would be lost at Claude's limit**: If Claude is the only developer and hits its usage limit, each refusal counts as a failed attempt, so three refusals use up the ticket. You never see this because your local model always takes over. The fix makes the ticket wait for the reset. Claude alone is a sound setup otherwise: here Sonnet passed 48 of its 55 developer attempts, at about $0.43 each.
>    Action: Ticket f204-02, Claude alone develops.
> 5. **I'd leave PyPI and its publishing CI for later**: Your friend doesn't need them. The repo is public, GitHub's main moves when you sign cards off, and the install command works from there. PyPI would add numbered releases and a rename of the whole code's folders, for one user. This drops the card's original goal for now, so here it is as text to plant.
>    Action: > Publish Softfield on PyPI: a GitHub Action on a version tag that runs the checks and publishes with trusted publishing, numbered versions with `doctor` saying when a newer one exists, the `softfield.*` rename, and the full test suite running on GitHub. For when more than one friend uses it.
> 6. **A clean install tested on every push**: A script installs Softfield in an empty home folder, configures it, and takes a small project that isn't in Python, without starting any real job. GitHub runs it on each push to main, with no password or secret. If a later change breaks installing, you hear it before your friend does.
>    Action: Ticket f204-07, the clean install proof.
> 7. **Your friend wouldn't inherit your preferences**: Today every lead job on their computer would read your own page: your CPU temperature, your LM Studio settings, how you like ADRs reviewed. Setup starts them on a short neutral page of their own instead, and offers yours as the alternative.
>    Action: Part of ticket f204-03, the setup command.
> 8. **Risk: the dashboard has no password**: The always-on service opens the dashboard to the whole network, and anyone who opens it can approve plans. That suits your home, but maybe not a shared flat or an office. I'd add an option that keeps it on their computer only, and say it plainly in the README, along with the fact that agents run commands with your friend's rights.
>    Action: Ticket f204-06, the service on this computer only.
> 9. **What computer does your friend have?**: The plan covers Linux, and Windows through WSL2 (Linux inside Windows). Windows on its own can't work, and a Mac has never been tried: at least the always-on service would need its own version. My recommendation: go ahead as planned if it's Linux or Windows. If it's a Mac, tell me and I'll add a ticket for it before you approve.
>    Action: Your answer: Linux, Windows or Mac.
> 10. **Does your friend pay for Claude?**: A Claude subscription is required, since Claude is the lead. A graphics card with a local model is optional: it saves Claude's allowance by developing first. Both setups are in the plan, so this changes no ticket. On a small Claude plan without a local model, expect the factory to wait at the limit often.
>    Action: Nothing to change; worth checking with them before they install.
> 11. **When should this run?**: This road is 16 tickets: 8 here, 6 on F121 and 2 for the README. At the recent pace that is roughly 3 hours of work, plus reviews and waiting for Claude's allowance, and about $27 (API-equivalent). All are the lead's, because they touch the runner. With 182 tickets ready, it would wait a long time in its current place. I recommend moving this card to the top: the other cards' tickets it needs then run early by themselves. The alternative is to leave it until your friend has a date.
>    Action: Your choice: top of the board (recommended) or where it is.
>
> Proposals:
> - A friend can install Softfield and use it on any project (plan)
