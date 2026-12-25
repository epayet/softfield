# ADR 65: A project started from the Projects page may be in JavaScript

- **Status:** Accepted (by the owner, 2026-12-25)
- **Date:** 2026-12-24
- **Deciders:** project owner (accepts), Claude (drafts)
- **Amends:** [ADR 48](48-start-a-project-from-the-projects-page.md) item 4 (the commands a `setup` job may run). Keeps [ADR 46](46-run-a-project-from-the-dashboard.md) item 7 (no job runs Docker).
- **Evidence:**
  - F425 (owner, 2026-12-24), from F121's review: since F121 the checks and gates run any language's commands, but a setup job may run only `uv`, git, `softfield` and `ss`, so it can't install or prove a JavaScript skeleton.
  - All five projects started from the page have Python checks. For two of them (duck-ascii-test, wardrobe-teller) the lead gave "the factory can only check Python" as a reason for its choice. squash-coach is Django because the form asked for it; video-game-guide is plain HTML, CSS and JavaScript with no build step.

## Decisions (⚑ = deviates from an earlier decision)
1. ⚑ **Every setup job may also run `npm` and `npx`,** whatever the form says. The form's "Built with" is free text and often empty, and the lead may be the one who recommends JavaScript.
2. **Packages' install scripts stay off.** A JavaScript project gets a committed `.npmrc` with `ignore-scripts=true` before its first install, so a package can't run code of its own on this machine just by being installed. `npm run` and `npm test` still work. A package that needs its script is named in ADR 00 for the owner.
3. **The setup never installs Node.** When `npm --version` fails, the reply says so and asks: install Node, or use another stack.
4. **Another language (Go, Rust, Ruby…) is still set up in a terminal** with `softfield init`; the setup job says so instead of handing over checks it couldn't run. Its tools join the list when a first project needs them.
5. **Still never Docker.** The owner's Run button proves the stack.

## Alternatives turned down
- **Only when the form names JavaScript** (the card's words): the runner would have to guess a language from "React", "Vite" or "any frontend", and an empty field could never lead to JavaScript. It would add little safety: `uv run` already starts any program.
- **Every language's tools now:** nothing here would prove them.
- **Docker for the setup job:** whoever can use Docker can act as root on this machine, and the job installs packages from the internet. A stack it left running could also hold a port the factory's own needs.

## Consequences
- The lead can recommend JavaScript when it suits the idea.
- **Risk:** npm downloads third-party code that then runs as the owner, when the tests or the linter run. That is already true of Python packages; item 2 removes the part that runs at install.
- The command list is a guard against slips, not a sandbox: `uv run` and `npx` can start other programs, so "never Docker" also rests on the job's instructions, as today.
- **Builds on** `SETUP_COMMANDS` and `bootstrap.md`; adds no setting, and makes nothing removable.

## What doesn't change
- The page's form, ADR 00's approval, the checks a project must pass, the terminal path.
