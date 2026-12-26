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

## The lead, 2026-12-24 09:14

> Approved by the owner on 2026-12-24: approved plan/f204: queued f204-07-clean-install-proof, f204-09-plant-tests-wait-for-the-answer; changed f204-08-readme-for-a-friend

## The lead, 2026-12-24 11:50

> The README ticket had already merged with the old wording, so I drafted one small new ticket to change it.
>
> 1. **Yes, it's systemd only**: `softfield service install` writes systemd services, so it needs a Linux that uses systemd, as Ubuntu does. Run anywhere else today, it writes two useless files and then crashes with a Python error. With the fix it writes nothing, says it needs systemd, and tells you to keep `softfield run` and `softfield dashboard` open in two terminals instead.
>    Action: Ticket f204-10, only the service needs systemd: a small one for the lead.
> 2. **The README drops the Linux limits**: I agree. The Linux requirement goes, and so do the remarks that a Mac and WSL2 (Linux inside Windows) were never tried. The part on always-on services says that this one command needs Linux with systemd. I keep the line saying Softfield was never installed on another computer, because it's still true and isn't about Linux. It can go once your friend has done it.
>    Action: Same ticket, f204-10.
> 3. **I'd keep one line for Windows**: "Anyone" is not quite true: on plain Windows every `softfield` command crashes at the start, because the code uses parts of Python that Windows doesn't have. Without a word on it, a Windows user would install Softfield and then hit an error they can't understand. So the README keeps one instruction: on Windows, install and run it inside WSL2.
>    Action: In ticket f204-10. Tell me if you want that line gone too.
> 4. **A Mac should work, but nobody has tried**: I read the code for what it needs from the system and found nothing that stops `setup`, `init`, `run` or `dashboard` on a Mac. One known difference: if the runner is killed by force, the commands it had started may keep running, because only Linux warns them. The README won't claim that a Mac was tested. If your friend has one, their install is the first real test.
>    Action: Nothing to do. What I found is in the card.
> 5. **Send the link after this change**: Your friend reads the README on GitHub, which gets the new version at a sign-off. If you sign this card off before the ticket merges, they see the old "Linux only" text.
>    Action: Hold this card's sign-off until f204-10 has merged, then send the link.
>
> Proposals:
> - Only the always-on services need Linux (replan)

## The owner, 2026-12-24 12:00

> trying a fresh install and got this: Adding a new directory:
>
>  /Users/mani/.local/share/uv/tools/softfield/lib/python3.13/site-packages/runner/instructions -- is the path correct? i thought it'd be just softfield not uv tools ... does that matter?

## The lead, 2026-12-24 12:03

> The path is right: answer yes and carry on. I added one small ticket so that `softfield init` explains the question before Claude asks it.
>
> 1. **Yes, the path is correct**: `uv tool install` gives each tool its own folder, and on this computer that is `~/.local/share/uv/tools/softfield/`. The `~/.local/share/softfield/live` folder you know is only for your own setup, where the runner updates itself from main. The difference doesn't matter: the `softfield` command works the same.
>    Action: Nothing to change on that computer.
> 2. **Answer yes to Claude's question**: It is Claude Code asking, not Softfield. The folder holds Softfield's own instructions, and the setup session needs to read some of them. Yes lets Claude read that folder freely; whether it asks before changing a file there depends on the session's permission mode, as in your project (https://code.claude.com/docs/en/permissions). If you answered no, the setup still starts, but Claude may not be able to open the pages its guide points to. In that case leave with /exit, run `softfield init` again in the same folder and say yes.
>    Action: Say yes and go on with the setup.
> 3. **Softfield should have warned you**: A long unknown path right after installing looks wrong, and your friend would stop there too. `softfield init` will say, just before it opens Claude, that this question may come, which folder it names, what is in it, and to answer yes. The README will say it in one sentence.
>    Action: Ticket f204-11, init says Claude asks for a folder: new, a small one for the lead.
> 4. **Softfield has now been installed on a Mac**: The path starts with `/Users`, so this is a Mac, and it got as far as opening Claude. The README's line "never installed on another computer" is no longer true. It will say that a first install on a Mac was started on 24 December, and that no job is known to have run there yet.
>    Action: Ticket f204-10, only the service needs systemd: reworded for this. The rest of it is as in my last reply.
> 5. **That install lacks the last two changes**: GitHub's main doesn't have this card's last two merged tickets yet: the new README, and the workflow page that the factory's instructions point to. So an install made today lacks them. You can finish the setup without them, but I'd wait for them before running real tickets there.
>    Action: After your next sign-off has updated GitHub, run `uv tool upgrade softfield` on the Mac.
> 6. **Tell me where else it stops**: This is the first real test on a Mac, and I have only read the code for that system, never run it. The steps still to try are finishing the setup with Claude, then `softfield doctor`, `softfield create`, `softfield run` and `softfield dashboard`. Skip `softfield service install`: it can't work on a Mac.
>    Action: Paste here whatever stops you or looks odd, as you did with this one.
>
> Proposals:
> - Only the service needs systemd, and init explains Claude's question (replan)

## The owner, 2026-12-24 12:12

> how will they know if there's a new version available? how to update? how to change config post initial setup or seeing current config?

## The lead, 2026-12-24 12:14

> Nothing announces a new version today, and no command shows the settings. Three new tickets fix that; they join the two that still wait in this replan.
>
> 1. **Knowing there is a new version**: Today nothing tells them. With the fix, `softfield` alone says when a newer one is out, and `softfield run` says it once a day. It compares the installed commit with the one on GitHub and sends nothing about them or their projects. It stays silent when offline, and your own setup never checks, since it already follows main.
>    Action: Ticket f204-12, the update command: new, for the lead.
> 2. **How to update**: Today: `uv tool upgrade softfield`, then stop `softfield run` and `softfield dashboard` and start them again. With the fix it is `softfield update`, which says which commit it left, which one it is on, and what to restart. It also replaces `softfield dashboard update`, which only works on your setup.
>    Action: Same ticket, f204-12.
> 3. **I wouldn't update by itself**: The runner already updates Claude Code by itself, so it could do the same here. I'd rather not: each of your sign-offs can put a new version on GitHub, and nothing tests an install before it goes out, since we dropped that script. A bad day on your main would stop your friend's factory without them doing anything. Being told and choosing when is safer.
>    Action: Nothing to do. Tell me if you want automatic updates instead.
> 4. **Seeing the current settings**: Today they have to open `~/.config/softfield/factory.toml`. With the fix, `softfield config` shows in plain words who does each job, the local model, how much of Claude is kept back, where the database and its copies are, and whose opinions apply. Inside a project it also shows what that project replaces. It says whether phone notifications are on, but never their address, because anyone who has it can read them.
>    Action: Ticket f204-13, the config command: new, for the lead.
> 5. **Changing a setting later**: Today: edit that same file, where each line is explained, then restart. With the fix, `softfield config edit` opens it in their editor and checks it when they close it, so a typing mistake shows at once. I left out a command per setting, because the file explains each one better.
>    Action: Same ticket, f204-13.
> 6. **Answering the setup questions again**: The likeliest big change is starting with Claude alone, then adding a local model. That touches several parts of the file, and today the README tells them to move the file away, run setup again and copy their lines back. `softfield setup --again` will do it: it keeps the old file beside the new one, carries the phone notifications over, and lists any value they had changed so they can put it back. This changes our rule that setup never touches existing settings, but only when they ask with `--again`.
>    Action: Ticket f204-14, setup asks again: new, for the lead.
> 7. **The dashboard won't show new versions yet**: If your friend runs Softfield as always-on services, they rarely look at a terminal and could miss the message. Showing it on the dashboard needs an Update button too, since you don't want terminal commands on its pages. I'd wait to see whether they use it that way: on a Mac there are no services, so a terminal is open anyway.
>    Action: Plant this if you want it kept: > The dashboard says when a newer Softfield is out, with an Update button that updates it and restarts the runner and the dashboard. For people who installed it from GitHub and run it as services. From F204, A friend can install Softfield and use it on any project.
> 8. **On the Mac you just installed**: That install won't have these commands until this work has merged and a sign-off has sent it to GitHub. Until then, use `uv tool upgrade softfield` and edit the settings file by hand. After that, one last `uv tool upgrade softfield` brings `softfield update` in.
>    Action: Run `uv tool upgrade softfield` on the Mac after the sign-off that follows these tickets.
>
> Proposals:
> - New versions, updating and settings after the setup, with the two tickets already waiting (replan)

## The lead, 2026-12-25 00:34

> Approved by the owner on 2026-12-25: approved plan/f204: queued f204-10-only-the-service-needs-systemd, f204-11-init-says-claude-asks-for-a-folder, f204-12-softfield-update, f204-13-softfield-config, f204-14-setup-asks-again

## The owner, 2026-12-25 13:23

> it doesn't seem that on setup it asks what model to use as lead with what thinking effort and what model to use at dev

## The lead, 2026-12-25 13:27

> You're right: setup never asks who leads or how hard it thinks, and it picks both models without saying so. I drafted two small tickets that add those questions.
>
> 1. **What setup chooses today without telling you**: Opus leads and Sonnet writes the code. The only question about models is "Who writes the code?", and its "Claude alone" answer doesn't say that means Sonnet. Changing either one means editing the settings file.
>    Action: Ticket f204-16, setup asks who leads: new, for the lead.
> 2. **The thinking effort is set nowhere, here included**: Softfield never tells Claude Code how hard to think. Claude Code then uses its own default, which is medium for the current Opus and Sonnet, unless you saved another level in Claude Code itself (https://code.claude.com/docs/en/model-config). With the fix, each Claude agent can have an `effort` line in the settings: low, medium, high, xhigh or max. `softfield config` shows it.
>    Action: Ticket f204-15, an agent's thinking effort: new, for the lead. It comes first, as the setup question relies on it.
> 3. **What setup will ask**: Five questions instead of three:
> 1. Who leads: Opus (default) or Sonnet.
> 2. How hard the lead thinks: Claude Code's own choice (default), or one of the five levels.
> 3. Who writes the code: Sonnet (default), Opus, or a local model found on the computer.
> 4. Whose opinions to start from, as today.
> 5. Where the database's copies go, as today.
>
> Pressing Enter at each one gives the same settings as now. This replaces my earlier limit of three questions.
>    Action: Ticket f204-16. `softfield setup --again` asks the same questions, with the present answers as defaults.
> 4. **I'd keep Opus as the default lead**: The lead plans, reviews and rescues failed tickets, so its mistakes spread to everything after it. Planning and reviews have run only on Opus here since late October, at about $1.40 a job, so I can't say how well Sonnet would lead. Sonnet is still worth offering to someone on a small Claude plan. A higher effort also uses the allowance faster, and the question will say so.
>    Action: Nothing to do, unless you want another default.
> 5. **One effort per model, not per job**: If your friend picks Opus both to lead and to write the code, the effort applies to both, and setup will say so. There is no separate effort question for the developer, to keep setup short: it is one line in the settings file. Fable isn't offered either, because it can bill extra credits on some plans, but the file accepts it.
>    Action: Nothing to do. Tell me if you want the developer's effort asked too.
> 6. **Terminal sessions keep Claude Code's own model**: These answers apply to the jobs the factory runs. The sessions that `softfield init` and `softfield lead` open in a terminal use whatever Claude Code is set to there, and `/model` and `/effort` change it.
>    Action: Nothing to do.
> 7. **One thing still to see in a real job**: Claude Code documents the effort option with no restriction, but doesn't say outright that it works for jobs without a terminal, which is how the factory runs them. I couldn't try it from here.
>    Action: After f204-15 merges, set an effort with `softfield config edit`, restart the runner and check that the next Claude job finishes normally.
> 8. **This gives F363 its setting**: F363, "todo: thinking effort used and try new model", is your idea from 6 December. These tickets let you choose the effort. They don't record which effort each job used or compare the results, so F363 stays open for that.
>    Action: Nothing to do: F363 stays as an idea.
>
> Proposals:
> - Setup asks who leads, how hard it thinks and who writes the code (plan)

## The owner, 2026-12-25 13:39

> i dont think the oplace where new projects go is confuigured or asked either?

## The lead, 2026-12-25 13:41

> I checked where that folder comes from and added one small ticket, so setup asks for it. Pre-flight passes for this card's three drafts; the two problems it reports are old F9 drafts.
>
> 1. **You're right: it is never asked, and nothing tells you it exists**: A setting for it exists, `[projects] root` in `~/.config/softfield/factory.toml`. But setup doesn't ask for it, the file setup writes has no such line, and neither `softfield config` nor the README mentions it. The only place you see the folder is "Goes in", on the Projects page, when you start a project.
>    Action: Ticket f204-17, setup asks where new projects go: new, a small one for the lead. It runs after f204-16, which changes the same questions.
> 2. **What happens today without it**: Softfield uses the folder that all your projects share, or `~/projects` when there are none yet or they don't share one. Here that gives `~/projects/epayet`. On a new computer it is `~/projects`, made when the first project is started. It can also move by itself: add one project from another folder, and the next new one goes to `~/projects`.
>    Action: Nothing to do. Once setup has written your answer, the folder stays put.
> 3. **What setup will ask**: A sixth and last question: which folder gets the projects you start from the dashboard. Enter keeps the folder used today. The answer goes in the settings file with an explanation, `softfield config` shows it, and `--projects <folder>` answers it in a script.
>    Action: Same ticket, f204-17. With the two tickets from my last reply, setup goes from three questions to six, and Enter at each one keeps today's behaviour.
> 4. **It doesn't apply to `softfield init`**: `softfield init` sets up the folder you run it in, wherever that is. The new setting is only for projects started from the dashboard, and the question will say so.
>    Action: Nothing to do.
> 5. **I'd keep it out of the dashboard**: The folder could also be made editable where the Projects page says "Goes in". I'd rather not: the dashboard has no password, so anyone who can open it could choose where on the disk Softfield writes.
>    Action: Nothing to do. Tell me if you want it editable there anyway.
> 6. **On the Mac you already installed**: You don't have to wait for this. Add two lines at the end of `~/.config/softfield/factory.toml`: `[projects]`, then `root = "~/code"` with the folder you want. It applies to the next project you start, with no restart.
>    Action: Add the two lines if `~/projects` isn't where you want new projects on that Mac.
>
> Proposals:
> - Setup asks who leads, how hard it thinks, who writes the code and where new projects go (plan)
