# F426: softfield init asks before taking a branch that isn't main or master

The planning thread behind F426's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-24 10:58

> When `softfield init` sets up an existing repo, say which branch the factory will work on and ask before taking one that isn't main or master, so a feature branch I happened to be on never becomes the project's main. From F121's review.

## The lead, 2026-12-24 12:24

> The plan is one ticket for the lead. It passes pre-flight; the four problems `check-tickets` listed are in other cards' set-aside tickets.
>
> 1. **You're right, and today nothing warns you**: On an existing repo, `softfield init` takes whatever branch you are on, writes it down as the project's main and never prints its name. From then on the factory branches from it, merges into it and pushes it, and `softfield doctor` finds that fine. This changes a decision of F121, Projects on any main branch, in any language, which took the branch without asking.
>    Action: Ticket f426-01.
> 2. **On any other branch it asks, and Enter means no**: On `my-feature`, init says the factory's commits would land there, mentions `main` or `master` if the repo has one, and asks y/N. No writes nothing and tells you to check your main branch out and run init again. It never switches branches for you. A repo whose real main is `develop` costs one `y`, once.
>    Action: Part of f426-01.
> 3. **On main or master it tells you, without asking**: I read your note as: always say the branch, ask only for an unusual one. So on `main` or `master` init goes ahead and its output names the branch the factory works on.
>    Action: Part of f426-01.
> 4. **A small addition: a flag for when nobody can answer**: Run from a script, init can't ask. It then stops, unless you give `softfield init --main develop`, which must name the branch the repo is on. It works like the `--previous` flag init already has for a forgotten project.
>    Action: Part of f426-01.
>
> Proposals:
> - softfield init asks before taking a branch that isn't main or master (plan)
