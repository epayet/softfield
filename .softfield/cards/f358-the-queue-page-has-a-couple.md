# Milestone F358: The queue lists everything you sent that the runner's next pick will apply

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f358-the-queue-page-has-a-couple-start`. Report: [`.softfield/reviews/f358-the-queue-page-has-a-couple.md`](../reviews/f358-the-queue-page-has-a-couple.md).
> Planted by the owner on 2026-12-05.

## Notes
the queue page has a couple of 'on its way' orange dotted boxes like 'On its way · softfieldApprove plan: f349 · applied at the next pick' -- but i don't think it has everything that the runner will pick up next? i don't think it has things like stuff i've planted that will asked next or just built. could it show what the runner will pick up next too?

## Today (read in the code and the data, 2026-12-07)
- `/queue` draws the plan the runner stored at its last pick. Between two picks (a ticket takes about 33 minutes), what the owner sends shows only as the dashed "On its way" lines, built by `queue.pending` (`factory_dashboard/queue.py`).
- `queue.pending` keeps only the requests in `ORDER_KINDS`: approve plan, reorder, project order, queue, set aside, pause, resume, reserve. Plants, messages, send-backs, ADR acceptances, sign-offs, review-again, archive, remove seed and the rest show nowhere on the page.
- On 2026-12-05, from 15:01 to 15:43, a developer worked on f350-01, and the owner sent 11 requests: 2 plan approvals, an ADR acceptance, 2 sign-offs, 5 plants (this card among them) and a change to one plant. The queue showed only the 2 approvals. The runner applied all 11 at its 15:43 pick. Only then did the 5 plants show up, as planner jobs.
- Reviews of cards whose tickets are all done already show, as `review` jobs in Jobs (F340 and F347 today).

## Expected outcome
While the runner works, the queue lists everything the owner has sent that its next pick will apply: what each one is and what it will become. Each item links to where it lives. Nothing the owner sends is missing from the page until the next pick.

## Done when
- Every open owner request (not done, not dismissed), from any project, shows in an "On its way" bay at the top of the queue's columns, oldest first, until the runner applies it.
- Each row names the request in the owner's words (a plant's first words, a card's key and title) and says what it becomes ("a new card; the lead answers it", "its tickets join the line", "signed off: nothing runs").
- Requests that will start work come first, under "Joins the line"; the others follow under "Changes, nothing runs".
- A change to a plant or a message is shown on the row it changes ("changed", or "cancelling"), not as its own row.
- Beyond four rows the rest fold under "N more on its way"; the fold stays as the owner left it across the 30 s refresh.
- Today's one-line strip and `ORDER_KINDS` are gone.

## How to test
1. While a ticket runs, plant an idea and send a message on a card's thread. Open `/queue` on your phone: both are in "On its way" under "Joins the line", each saying what it becomes.
2. Sign off a card: it shows under "Changes, nothing runs".
3. Edit the planted idea from the Planning page: its row says "changed", and no second row appears.
4. After the runner's next pick, the rows are gone and the plant and the message show up as planner jobs in Jobs.

## Before and after
- `/queue`

## Decisions
Mock-up: [`f358-mockup/on-its-way-bay.html`](f358-mockup/on-its-way-bay.html).

**Builds on** `queue.pending` and its `Pending` row, the dashed "on its way" look already on the page (`.queue-page .way`, `--opus` dashed), and the helpers the planning desk's Coming seeds already use for the owner's words (`owners_words` in `runner/requests.py`; `open_changes` and `CANCELLING` in `factory_dashboard/overview.py`; `coming.coming` is the example to follow). It adds no table, no setting, no job kind and no page. **Makes removable** (ADR 52 item 5): `queue.ORDER_KINDS` and today's one-line strip (the `{% for p in pending %}` loop in `queue.html` and its `.queue-page .way` rules), both removed in f358-02.

- **D1 What shows.** Every `owner_requests` row with `done IS NULL AND dismissed IS NULL`, from every project, ordered by id. Skip `dismiss` (it only clears a refusal) and `priority` (retired). A `change` (subject: the id of a plant or a message) is not a row. It marks the row it changes: "changed" for an edit, "cancelling" when its value is `{cancel: true}`, using `open_changes` as the desk does. If the change's target is no longer open, the change is not shown at all.
- **D2 The shape.** `queue.pending(conn) -> list[Pending]`. `Pending` becomes `project`, `kind`, `what` (the request in the owner's words), `becomes` (what the next pick makes of it), `joins` (a bool: it will start work), `link` (where it lives) and `change` (`""`, `"changed"` or `"cancelling"`). One table, `queue.WAY`, maps each kind to its words and to `joins`; it replaces `ORDER_KINDS`. The words for each kind, `{key}` being the card's upper-case short key and `{title}` its title from the card's heading (as `_card_titles` in `factory_dashboard/coming.py` reads it):

  | kind | what | becomes | joins | link |
  |---|---|---|---|---|
  | plant | "Plant · " + the title, else the first 80 characters of the text | "a new card; the lead answers it". With `ask: false`: "a new card, kept as an idea". With `build: true`: "a new card the lead plans; approved on its own" | yes (no when `ask: false`) | `/planning` |
  | plan_message | "Your message on {key}, {title}" | "the lead answers it" | yes | `/planning/{card}` |
  | send_back | "Sent back on {key}: {proposal id}" | "the lead revises it" | yes | `/planning/{card}` |
  | approve_plan | "Approve plan · {key}, {title}" | "its tickets join the line" | yes | `/planning/{card}` |
  | review_again | "Review {key} again" | "its review runs again" | yes | `/planning/{card}` |
  | queue | "Try again · {ticket}" | "the ticket joins the line" | yes | `/tickets/{ticket}` |
  | new_project | "New project · {name}" | "its setup runs first" | yes | `/projects` |
  | reorder, project_order | "The board's new order" / "The projects' new order" | "the line follows it" | no | `/board` / `/projects` |
  | pause, resume | "Pause" / "Resume" | "the line holds" / "the line goes on" | no | – |
  | reserve | "Reserve · {subject} {value}" | "the line follows it" | no | – |
  | set_aside | "Set aside · {ticket}" | "it leaves the line" | no | `/tickets/{ticket}` |
  | accept_adr | "Accept ADR {value} · {key}" | "accepted; nothing runs" | no | `/planning/{card}` |
  | signoff | "Sign off · {key}, {title}" | "signed off; nothing runs" | no | `/planning/{card}` |
  | reject | "Won't do · {proposal id} on {key}" | "closed; nothing runs" | no | `/planning/{card}` |
  | archive | "Archive {key}" / "Bring back {key}" | "nothing runs" | no | `/planning/{card}` |
  | drop_seed | "Remove seed · {key}" | "nothing runs" | no | `/board` |
  | pause_project, resume_project, archive_project, unarchive_project, forget_project | "Pause {project}", "Resume {project}", "Archive {project}", "Bring back {project}", "Forget {project}" | "its tickets wait" / "its tickets go on" / "it leaves the line" / "it comes back" / "it leaves every list" | no | `/projects` |

  A kind missing from `WAY` shows as its kind name with "at the next pick", so a new request kind is never hidden. A test checks that every request kind in `runner/requests.py` has a row in `WAY`.
- **D3 No place, no guess.** The rows carry no number and no position: the runner works out the order at its next pick, and the dashboard orders nothing itself (F339's direction). The bay's head says when: "at the runner's next pick, after the job it is on".
- **D4 The look (f358-02), as the mock-up.** A bay at the top of `.q-cols`, before the fast lane, headed "On its way" with a count. It has two sub-heads, "Joins the line" and "Changes, nothing runs", each shown only when it has rows. Rows are drawn in the queue's row shape: a dashed `--opus` edge and outline, no number, a `+` in the number column for "joins", a project plate, `what` in the row's title type, and `becomes` in muted words. A "changed" or "cancelling" tag sits beside the title. Up to four rows show; the rest fold in a `details` with the id `q-more-way`, which the page's existing fold script keeps open across refreshes. No new colour or token.
- **D5 Not here.** The Overview's Queue panel stays as it is. F355, The queue shows what works now first, moves the row at work. Whichever card lands second keeps the row at work above this bay.

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | every-request-on-its-way | D | 3 | – | D1–D3: `queue.pending` and `WAY` |
| 02 | on-its-way-bay | D | 3 | 01 | D4: the bay on `/queue`, the strip removed |
