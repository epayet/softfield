# Milestone F439: Clean-ups from reviews: Sign off button, the lead's messages, Agents filter

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F65 · **Edited:** no
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: factory_dashboard/templates/thread.html and factory_dashboard/templates/milestone.html each draw the Sign off button, its "Signing off" shape and its status; share one partial, about 8 lines less. From F65's review.
- Simpler: in runner/planner_job.py, `_setup_said` and `run_planner` each look up the runner's message or the owner's request with the same lines; make both use one function, about 12 lines less. From F267's review.
- Simpler: in `factory_dashboard/agents.py`, `efficiency`, `agents_roles`, `by_kind_data` and `rating_data` each build the same project and milestone filter by hand; build it in one helper, about 15 lines less. From F179's review.

## Expected outcome
Three things written two to four times are written once, and nothing you see changes: the Sign off button on a card's two pages, how the lead's jobs read the message they answer, and how the Agents page keeps to one project and milestone.

## Done when
- the Sign off button, its "Signing off" shape and its status come from one partial, and a card's planning page and milestone page look and work as before (f439-01)
- a planner job and a setup job read the message they answer through one function, with the same prompts and the same notes as before (f439-02)
- the Agents page's four tables and charts take their project and milestone filter from one helper, with the same numbers as before (f439-03)
- all gates pass

## What I found (2026-12-26)
- **Sign off:** `factory_dashboard/templates/thread.html` and `factory_dashboard/templates/milestone.html` have the same button, ids, request, template and words. Only the classes differ: `btn go`, `pill asked` and `aside` on the thread; `press`, `pill signing` and `say` on the milestone page. The thread also wraps the button in a `row-of`, but not the "Signing off" shape a reload shows; right after a press, the shape is already inside the `row-of`.
- **Not a third copy:** "Drop this round" in `factory_dashboard/templates/thread.html` has the same press pattern with another request, words and ids. It stays.
- **The message:** in `runner/planner_job.py`, `_said` reads an owner's request; `run_planner` reads the runner's message itself; `_setup_said` does both again. Only the setup has a first round with no message (`m1`, no `#`). `_waiting` skips the runner's messages before it calls `_said`, so `_said` can learn to read them.
- **Its tests:** `tests/runner/test_loop.py` runs a look at a blocked ticket, a setup's first round and the owner's message to a setup. Nothing runs a setup on the runner's message (`m1#m12`), nor either job on a message that is gone.
- **The filter:** in `factory_dashboard/agents.py` the same five lines are in `efficiency`, `agents_roles`, `by_kind_data` and `rating_data`. `factory_dashboard/tickets.py` and `factory_dashboard/jobs.py` build longer lists of conditions of their own: they stay.
- **Its tests:** `tests/factory_dashboard/test_agents.py` checks the milestone filter on the efficiency table and the by-kind bay, not on the roles table or the ratings.
- **F211's waiting tickets** f211-03 and f211-05 change the same Sign off sections, and f211-03 makes the button plain while a plan is open. Either order works: the classes are the partial's to be given.

## Decisions
- **D1.** `factory_dashboard/templates/_partials/sign_off.html` draws the "Signing off" shape or the button, its template and its status, from `review` and `project`. Each page includes it in a `with` block giving three classes: `button_class`, `shape_class`, `status_class`. The section around it stays each page's own, and no CSS changes.
- **D2.** `_said(s, row)` in `runner/planner_job.py` reads both kinds of message, the owner's and the runner's. `run_planner` calls it for both, and `_setup_said` keeps only the first round's case and calls it for the rest.
- **D3.** `_only(project, milestone)` in `factory_dashboard/agents.py` returns the condition and its parameters; the four functions use it.
- **Builds on** what is there; no new module, setting or page. The copies go in the same tickets.

## Tickets
- f439-01-sign-off-drawn-once (developer, refactor): D1
- f439-02-one-reader-of-the-message (lead, refactor, as `runner/` is protected): D2
- f439-03-agents-filter-built-once (developer, refactor): D3
