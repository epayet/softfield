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

## The lead, 2026-12-24 02:06

> Approved by the owner on 2026-12-24: approved plan/f204: queued f204-01-any-local-model, f204-02-claude-alone-develops, f204-03-softfield-setup, f204-04-guide-in-the-project, f204-05-which-softfield, f204-06-service-on-this-computer-only, f204-07-clean-install-proof, f204-08-readme-for-a-friend; F204 goes first on the board, in the fast lane

## The runner, 2026-12-24 04:04

> f204-07-clean-install-proof blocked: check-all failed; the work is on task/f204-07-clean-install-proof.
> Its work is on task/f204-07-clean-install-proof; its run's logs are in .softfield/var/runs/20261224-035604/f204-07-clean-install-proof.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-24 04:17

> I brought the blocked ticket back with its finished work kept, and added one small ticket for the test that blocked it. Pre-flight reports only that the blocked copy still exists, and the runner removes that copy when the plan is applied.
>
> 1. **What went wrong**: The install proof itself is finished, and its own tests passed. It was blocked by one dashboard test that has nothing to do with it: 5418 tests passed and that one failed. The same tests passed on main straight after, so the runner blamed the ticket.
>    Action: Nothing to do: points 2 and 3 are the fix.
> 2. **Fix the test first**: The test presses Ask · fast lane on an idea, sees the plate turn "on its way", and reads the database at once. The plate turns before the server has answered, so now and then nothing is stored yet. The page is right; the test is too quick. Three other tests are written the same way, so one small ticket makes all four wait for the answer.
>    Action: Ticket f204-09, new, for the lead. It changes tests only.
> 3. **Keep the finished work**: Try again would start from nothing and pay for the work a second time (it cost $2.00). The reworked ticket brings the finished work over from its branch, reads it once as a reviewer, and runs the install script again. It is now easy enough for Sonnet instead of Opus. It waits for the test fix, so the same failure can't block it again.
>    Action: Ticket f204-07, reworked. The README ticket, f204-08, still follows it unchanged.
> 4. **What the proof found**: On your computer, in an empty home folder, the script installed Softfield, configured it and took a small project that isn't in Python. uv downloads Python 3.13 by itself when it's missing, and `uv tool upgrade softfield` moves your friend to the newest version. The run on GitHub is still untested: the first push after this merges will prove it.
>    Action: Nothing to do. The ticket writes this in the card, and the README ticket uses it.
> 5. **One unlucky test can block good work**: This can happen again with any other test that fails now and then. When a lead ticket's tests fail but main's pass, the runner blocks it without trying them a second time. I suggest running only the failed tests once more: if they pass, the ticket merges and the test is reported for repair. The risk is that a real bug that shows only sometimes could slip through, which is why the report matters. It changes a gate, so it needs an ADR and its own card.
>    Action: Plant this if you agree: > When a lead ticket's check-all fails and main passes, run only the failed tests once more on the ticket's branch. If they pass, merge it and file a bug ticket naming the test that fails now and then; if they fail again, block it as today. Needs an ADR, since it changes a gate. From F204, where a dashboard test blocked the finished install proof.
>
> Proposals:
> - Bring the install proof back, after fixing the test that blocked it (replan)

## The owner, 2026-12-24 08:55

> I don't think a clean install script that we test on GitHub is worth it

## The lead, 2026-12-24 08:57

> I dropped the install script and its GitHub run from the plan. The only thing pre-flight reports is the old blocked copy of f204-07, which the runner removes when the plan is applied.
>
> 1. **The install script and its GitHub run are dropped**: I agree. It was about 340 lines to maintain, tests included, for one friend. It already ran once on your computer, in an empty home folder, and every step passed: install, setup, a small project that isn't in Python, and a dry run. Your friend's own install at sign-off is the real proof.
>    Action: Ticket f204-07 no longer builds either. The finished script stays in git history only.
> 2. **One small fix from that work stays**: The installed package lacks the workflow page that Softfield's instructions and every ticket point to, so on your friend's computer the agents couldn't open it. The fix is a couple of lines and a test. The ticket keeps its old name, clean-install-proof, because a blocked ticket has to come back under the same name.
>    Action: Ticket f204-07, cut down to this fix.
> 3. **The README ticket no longer relies on the script**: It was going to copy its commands from the script. It now uses the notes of what worked, which I moved into the card. It will still say that Softfield has never been installed on another computer, until your friend has done it.
>    Action: Ticket f204-08, reworded.
> 4. **The test fix stays**: Four dashboard tests sometimes read the database before the server has answered. One of them blocked this ticket, and they could block any other ticket the same way, so the fix is worth having without the script.
>    Action: Ticket f204-09, unchanged since my last reply.
> 5. **What you give up**: If a later change breaks installing, nothing warns you: you hear it from whoever installs or upgrades next. That is fine for one friend. It would be worth another look if Softfield goes on PyPI for more people.
>    Action: Nothing to do.
>
> Proposals:
> - F204 without the install script: a packaging fix, the test fix and the README (replan)

## The owner, 2026-12-24 09:07

> Ah and I don't believe we should say it's Linux only. The service install command might be but anyone should be able to run aoftfield run dashboard init etc. Drop the limitations from readme and just say that one command is Linux only. And in fact it's systemd only ?
