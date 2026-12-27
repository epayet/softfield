# Milestone F357: Turn down a review's idea, with an optional reason the next reviews read

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f357-i-currently-just-ignore-the-ideas-start`. Report: [`.softfield/reviews/f357-i-currently-just-ignore-the-ideas.md`](../reviews/f357-i-currently-just-ignore-the-ideas.md).
> Planted by the owner on 2026-12-05.

## Notes
I currently just ignore the ideas from the reviews that I don't think are worth it. I wonder if i should have a button to dismiss and say why i don't want it optionally if that help the factory learn about ideas i like and the ones i don't?

## Plan (lead, 2026-12-07)
- **Why:** the reviews have written 81 quoted ideas in 49 reports; 47 plant requests name an idea, so about 40% were left alone. A plate left alone says nothing: not seen yet, not now and never look the same, and the next review can't tell them apart. F343's two ideas (the "Working now" tag opening the job's page; a gate refusing a branch that changes none of its `tests:`) are both still open today.
- **Outcome:** each idea plate gets "Turn down…", with an optional "Why not?". The plate folds to one line, and every review after that reads your last answers to its ideas, planted ones (in your words when you changed them) and turned-down ones with their reasons, before it writes "What next".
- **Learning stays light here:** the reviewer reads your answers; turning a pattern of answers into a lasting rule is F180, The factory's memory's job (its weekly report), joined by the stretch ticket 04.

## Outcome
You answer every idea, yes or no, in one or two taps, and the reviews stop offering what you keep turning down.

## Done when
- a plantable idea plate shows "Turn down…" after its Plant buttons; it opens a one-line "Why not? (optional)" box and a Turn it down button
- Turn it down shows the plate on its way at once (dashed orange edge), and after the runner's next pick the plate is one dim line: "Turned down", your reason quoted when you gave one, and a "Plant after all…" fold holding the usual buttons
- planting after all, or turning down after a plant was refused, works: the latest answer to an idea decides its plate, after a reload too
- the review job's brief lists this project's last 20 answers to ideas, newest first, each as planted, planted in your words, or turned down with its reason (or "no reason given"), and asks the reviewer to weigh new ideas against them
- the thread's review, the milestone page's sheet and (once F59 is built) the weekly report all show the same plate

## Decisions
- **D1. The `turn_down` request** (`runner/requests.py`, beside `PLANT`; and in `KINDS` of `factory_dashboard/requests.py`): subject the idea's id (`f343/1`), posted to the idea's project (the same project its Plant buttons post to). Value JSON `{"text": <the idea's words>, "why": <the owner's words, may be empty>}`; `why` is cut to 500 characters, never refused for its length (owner, 2026-10-08). The runner checks the value is a JSON object with a string `text`, else refuses with why. It changes no file and makes no commit: its result is `turned down`. No Claude job.
- **D2. An idea's state** (`review_ideas` in `factory_dashboard/milestones.py`): the latest request across `plant` (matched as today) and `turn_down` (matched by subject = the idea's id) decides. `Idea.state` gains `"turned down"`; `Idea.said` holds the `why` (empty when none). A `turn_down` still open is `"on its way"`, as a plant's is.
- **D3. The plate** (`_partials/idea.html`, CSS beside F164's `.idea …` in `dashboard.css`): "Turn down…" is a `<details>` fold like the proposal's "Reject…" (`templates/proposal.html`), after Edit first. Inside: an `<input>` "Why not? (optional)" and a plain Turn it down button whose `hx-on::config-request` puts the box's words in the value's `why`, as F302's Edit first does for `text`. A turned-down plate drops its quote's size and colour to `--muted`, its edge to the rule colour, and shows "Turned down" and the reason; the Plant buttons and Edit first move into a "Plant after all…" fold. No new token: ink, rules and muted only (a turn-down is not a failure, so no `--fail`).
- **D4. The reviewer reads your answers** (ADR 52's review brief, `REVIEW` in `runner/prompts.py`, so `REVIEW_FACTORY` too): a new `{answers}` field, filled by `idea_answers(conn, project) -> str` in `runner/review_job.py`, from `owner_requests` alone (no sign-off sheets parsed): this project's last 20 `plant` requests with a `from` and `turn_down` requests, newest first, one line each, `- f343/2, turned down: "<why>" — <idea text>`, `- f302/1, planted in your words: <text>`, "none yet" when empty. The brief says: weigh each new idea against them; a reason applies to ideas like it, not to a whole area; never drop a security finding for it.
- **D5. Silence stays silence.** An idea nobody answered is not counted as turned down: it may not have been read yet.
- **D6. Builds on** F164's plate and request pattern, F302's `config-request` edit, F327's "your words" and the proposal's Reject… fold. **Makes removable:** nothing; no table, setting or job kind is added (one request kind).
- **D7. The request kinds live in `runner/planner.py`** (replan, 2026-12-26): `PLANT`, `TURN_DOWN` and `TURNED_DOWN` join `PLAN_MESSAGE` and `APPROVE_PLAN` there, and `runner/requests.py` names them again (`PLANT = planner.PLANT`), so no other importer changes. `runner/review_job.py` imports them from `runner/planner.py` at its top.

## Replan (lead, 2026-12-26): f357-03 blocked on `imports`
- **What happened:** f357-03's work is complete on `task/f357-03-reviews-read-your-answers` (commit `4d775b40421b`): lint, mypy, size, tests and e2e passed. Only `imports` failed: `idea_answers` and its helper import `runner.requests` inside functions, which makes 9 in `runner/review_job.py` where ADR 55 allows 7. The other 7, all of `runner.milestone`, were there before.
- **Why it couldn't import at the top:** `runner/requests.py` imports `runner/loop.py`, which imports `runner/review_job.py`. The plan (D4) put the function there without checking this.
- **Ruled out:** raising the allowance (ADR 55 item 5: it only goes down); moving `idea_answers` to `runner/milestone.py` (it is in the same circle); a new module for three names.
- **Checked:** `runner/planner.py` imports only `look`, `memory`, `prompts`, `config` and `tasks`, none of which reaches `review_job`.
- **Also found:** the first version removes "From F28's review." only at the end of a plant, while the plate (`_sent_words` in `factory_dashboard/sheet.py`) removes it anywhere; f357-03 now asks for the second. f357-04 left out `runner/planner_job.py`, which builds the report's prompt, and didn't say that an idea's id is unique in one project only.

## Before and after
- `/planning/f343`
- `/milestones/f343-the-queue-could-show-what-s`

Mock-up: [`.softfield/cards/f357-mockup/turn-down.html`](f357-mockup/turn-down.html).

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | turn-down-request | lead | 3 | – | D1, D2 |
| 02 | turn-down-on-the-plate | developer | 3 | 01 | D3 |
| 05 | move-the-idea-request-kinds (move only) | lead | 2 | 01 | D7 |
| 03 | reviews-read-your-answers | lead | 3 | 01, 05 | D4, D5, D7 |
| 04 | weekly-report-reads-turn-downs (stretch) | lead | 3 | 03, f180-08 | – |
