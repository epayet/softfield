# F425: A project started from the Projects page can be in JavaScript

The planning thread behind F425's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 10:58

> Let a project started from the Projects page be in another language than Python: when the form names one, its setup job may also run that language's own tools (npm and npx for JavaScript), still never docker. From F121's review. -- why never docker? are projects using python only when being created atm?

## The lead, 2026-12-24 12:23

> Both questions are answered below, with a small plan: one ADR and one lead ticket. It lets a project started from the page be in JavaScript, and Docker stays off limits to the setup job.
>
> 1. **Are new projects Python only at the moment?**: From the Projects page, in practice yes. The setup job can only run Python's tool (uv), git and Softfield's own commands, so it can't install or test a JavaScript project. All five projects you started there have Python checks. On duck-ascii-test and wardrobe-teller the lead even gave that limit as a reason for picking Python. video-game-guide is plain HTML, CSS and JavaScript, which needs no install. From a terminal, `softfield init` has worked with any language since F121, Projects on any main branch, in any language.
>    Action: Ticket f425-01 removes the limit for JavaScript.
> 2. **Why never Docker?**: Mainly safety: whoever can use Docker can act as root on this machine, and the setup job installs packages from the internet. Also, only the factory runs your apps, always from main. A stack left running by a job could hold a port your app needs. The cost is that the Docker part is first tested when you press Run. If first runs often crash, I'd have the runner build the stack itself with one fixed command, rather than give Docker to the agent.
>    Action: Keep the rule (ADR 46 item 7).
> 3. **I'd allow npm and npx every time, not only when the form names a language**: "Built with" is free text: the runner would have to guess the language from "React", "Vite" or "any frontend". You left it empty on three of your five projects, and then the lead could never recommend JavaScript. Limiting it would add little safety, because the job's Python tool can already start any program.
>    Action: ADR 65 item 1. This differs from your note, so say if you'd rather keep it tied to the form.
> 4. **The risk with npm, and what limits it**: An npm package can run its own code on your machine just by being installed. Each JavaScript project will start with a setting that turns this off (`ignore-scripts`, https://docs.npmjs.com/cli/v11/using-npm/config). The package's code still runs when the tests or the linter use it, as with Python packages today. A package that needs its install script will be named in ADR 00 for you to see.
>    Action: ADR 65 item 2, built in f425-01.
> 5. **Other languages still start in a terminal**: Go, Rust, Ruby and the rest wait until you have a first project in one, since nothing here would prove them now. If the form asks for one, the setup will say so and offer the nearest stack it can do, instead of handing you checks that never ran.
>    Action: ADR 65 item 4.
> 6. **Node must be installed on this machine**: I couldn't check from here whether Node is installed where the runner can find it. The setup job will check first. If it's missing, it installs nothing and asks whether you want to install Node or use another stack.
>    Action: Built in f425-01. The real test is your sign-off: start a small JavaScript project from the page.
>
> Proposals:
> - ADR 65: A project started from the Projects page may be in JavaScript (adr)
> - F425: a project started from the Projects page can be in JavaScript, one lead ticket (plan)
