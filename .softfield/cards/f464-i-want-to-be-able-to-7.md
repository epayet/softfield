# Milestone F464: A review says the lines added and removed, and links its commits on GitHub

> **State:** ready · **Origin:** owner
> Planted by the owner on 2026-12-27.

## Notes
I want to be able to see lines added and removed when a milestone is done in the review and review summary form conversation, a bit like a pr would say. I also want a GitHub diff link if origin is there to see all the commits added by the milestone

## Outcome
A finished milestone's review says how much code it added and removed and lists its commits, on the card's conversation and on its page. Each commit opens its diff on GitHub once it is there.

## Done when
- F450's conversation has a closed "Code" fold in its review that reads "+257 −81 · 5 commits"; open, it lists the five commits with their own lines
- F437's page has a "Code" plate with "+133 −35", and each of its three commits opens its diff on GitHub
- a commit that no sign-off has pushed yet shows without a link, and the list says when the links come
- a project with no `origin`, or one that isn't on GitHub, shows the same list with no link and no word about GitHub
- on a reviewed card's page the code lines are said once, in the plate, and no longer under "What it cost"

## What we know (2026-12-27)
- **The numbers exist.** F296 (Show each milestone's net code lines on its card in the board) keeps `code_added` and `code_removed` on each merged ticket, beside its `commit`; `code_lines` in `factory_dashboard/queries.py` sums them. Today they show only inside "What it cost" at the bottom of a reviewed card's page, never on the conversation.
- **They count code only:** not `tests/`, `docs/`, `.softfield/` or Markdown (`Git.commit_code_lines`). For all files the row keeps one number, `lines_changed`, added and removed together: F437 is +133 −35 in code and 906 lines in all.
- **A milestone's commits aren't in one piece on main,** so one GitHub comparison can't show only its work. From F437's first commit to its last there are 21 commits: its 3, one of F436's tickets, and 17 sign-offs, plans, plants and runner records. F435's three have two of F357's tickets between them. Its `-start` to `-done` tags are far worse: the `-done` tag is the owner's sign-off, a day and dozens of cards later.
- **GitHub gets the commits at sign-off** (ADR 42): the review is read before that, so its own commits aren't there yet, unless a later card's sign-off already pushed main past them. A push from the runner moves the local `origin/<main>`, so one local git call tells which commits are there.
- The dashboard already asks git about the remote on the Memory page (`push.remote_of`).
- **Ruled out:** a branch per milestone holding only its commits, pushed for a clean comparison (it conflicts whenever a ticket builds on another card's change, and ADR 42 pushes main and `-done` tags only); pushing before sign-off (ADR 42 turned it down).

## Decisions
- **D1. A list of commits, each with its own link,** in place of one comparison link. A row is a merged ticket: its name (to its ticket page), its commit's first 7 characters, its lines. Only merged tickets with counted lines are in it, so the rows add up to the total.
- **D2. Code lines only,** F296's count, with its note "added, removed: tests, docs and Markdown left out". Nothing new is stored.
- **D3. Links come from local git, never the network:** `commit_pages(repo, commits) -> dict[str, str] | None` in `runner/push.py`, a commit's full sha to its GitHub address. None when there is no `origin`, it isn't on github.com, or git can't answer; a commit not on `origin/<main>` isn't in the dict. At most one git call for all the commits, whatever their number.
- **D4. One reader and one partial for both pages:** `code_part(conn, project, repo, key) -> CodePart | None` in `factory_dashboard/sheet.py` and `factory_dashboard/templates/_partials/code_part.html`. None with nothing counted: no fold and no plate.
- **D5. After what changed and how to test** (the owner's rule: numbers come after). On the conversation, a closed fold between "How to test" and "Ideas from this review"; on the page, a plate just above Sign off. In the rules' ink: no colour says good or bad (F296 D4).
- **D6. Builds on and removes** (ADR 52 item 5): it builds on F296's columns, `.codebar` and `push.remote_of`'s module; on a reviewed card's page the "Code lines" row and "code +98 lines" leave "What it cost". A card with no review yet keeps its row in Results.
- **D7. The picture is** `.softfield/cards/f464-mockup/code-and-commits.html`.

## Before and after
- `/planning/f450`, tap "Code"
- `/milestones/f437-i-think-we-already-have-logic`

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | commit-pages-on-github | lead | 2 | – | D3 |
| 02 | code-fold-on-the-conversation | developer | 3 | 01 | D1, D2, D4, D5, D7 |
| 03 | code-plate-on-the-card-page | developer | 2 | 02 | D4, D5, D6, D7 |
