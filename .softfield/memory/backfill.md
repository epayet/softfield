# The backfill: what the factory learnt before it had a memory

The one-off backfill of ADR 59 item 2 (F180's ticket f180-09, 2026-12-10). It went through the lessons written so far: the reviews' "How the work went" (and "Lessons"), ADR 02's learnings log, the lead's session narratives in `.softfield/sessions/` and the escalations under `.softfield/var/runs/`. It also read the preference files line by line: the author's `owner.md` and `engineering.md` and Softfield's `.softfield/project.md`. No file of your own was in `~/.config/softfield/` yet. Each lesson was checked against today's `lead.md`, `task-writing.md`, `known-range.md`, the two `developer.md` files and the gates. One that a file already holds, or that a check already catches, is left out.

Each quoted line waits on the Memory page under "Waiting for you", to keep or drop. A Remember is added to your file, dated; a Forget or a Change acts on the one line it quotes. Everything kept still leaves `owner.md` under 4,000 words, `engineering.md` under 1,000 and `project.md` under 2,000 (a test checks it).

The last two parts aren't memory. Craft that every owner needs belongs in the shipped `lead.md`, so it is written as a plant idea for a Softfield card. Notes for the local developers are for the lead to place.

## Taste

> Remember (engineering): **Measure before you fix:** find the cause with one real run, or one timed run before and after, before changing anything. A fix built on a guess fixes the wrong thing.
From F7's, F175's, F270's and F305's reviews (f7-06's probe found `PWD` where two fixes had guessed; F175's measure moved the blame from killed jobs to test hooks; half of F270's diff did nothing).

> Remember (engineering): **Retire a field or a state in two steps:** first the new source of truth also writes the old one, then the old one goes, so main works after every change.
From F222's review (the board's order replaced the priority field with main right after every ticket).

> Remember (engineering): **One rule, one place:** when two pages or modules must say the same thing, both call one function; never copy the code or the rule.
From F55's, F100's, F314's, F343's and F358's reviews (one `proposal_state` gave "settled" one meaning; copied routes and rewritten helpers brought back the bugs the shared ones avoid, and F314's review cut 150 lines of copies).

> Remember (engineering): **Housekeeping never breaks the main path:** a clean-up added to a path every command takes must not be able to fail that path.
From F175's review (temp-folder cleaning on a full disk).

> Remember (engineering): **Store times in UTC and show them in local time;** a test of a clock runs with the time zone set somewhere other than the machine's.
From F187's review (UK winter hid both reset-time bugs until 28 March).

## Planning

> Remember (you): **A fix to how I steer goes first:** when a button I press fails or a page blocks my review, its fix goes in the fast lane, not to its turn on the board.
From F104's, F186's and F22's reviews (a one-line fix that blocked F54's review waited three days; a sign-off button's fault waited five).

> Change (you): **The owner wants to learn how the workflow performs,** → **The owner wants to learn how the workflow performs,** and plans to ship Softfield for other owners (ADR 41, ADR 59): keep workflow knowledge tool-neutral and in the repo, and keep their own preferences out of the package. See "Reporting" in `lead.md`.
From ADR 59 item 1 (owner, 2026-11-30: "I don't want to ship softfield with MY personal preferences") and ADR 41; the line still says ADR 02 is "waiting for more milestones".

> Change (softfield): **Steering from the planning room comes first** → **Steer from the planning room** (owner, 2026-10-06): the owner plans and redirects work from `/planning` rather than stopping the runner for a terminal chat. Each terminal session with notes should leave the room able to take that kind of session next time.
From F6's review and `lead.md`'s steering loop: F6 and the tickets the line names (f5-12, f5-18, f6-12, f6-13) are built.

> Change (softfield): **Priorities (owner, 2026-10-02), in order:** → **The aim** (owner, 2026-10-02): a management system, not a dashboard: lots of work planned ahead, run with little supervision, watched live from a phone on the home Wi-Fi. The board's order decides what runs next (ADR 45).
From F15's and F222's reviews and ADR 45 (owner, 2026-10-22: "it should just follow the board order"). Of the seven priorities, the runner taking any ready ticket (F4, F101), a backlog, reviewing from the dashboard (F164) and adding features from it (F6, F31) are built. This line and the eight below it replace the list with its aim.

> Forget (softfield): 1. the runner works on its own
From the same: built (F4, F101).

> Forget (softfield): 2. a backlog of features
From the same: the board holds it.

> Forget (softfield): 3. reviewing features from the dashboard
From the same: built (F164, F216).

> Forget (softfield): 4. nice visuals
From the same: now the board's order.

> Forget (softfield): 5. more cloud workers
From the same: now the board's order.

> Forget (softfield): 6. adding features from the dashboard
From the same: built (F6, F31).

> Forget (softfield): 7. faster, parallel workers
From the same: now the board's order.

> Forget (softfield): The aim is "a management system, not a dashboard"
From the same: the aim moves into the Change above.

## Reviews

> Change (you): 4. **End with the exact approval command** → 4. **End by saying where to accept it:** the Accept button on the card's thread on the dashboard, or `softfield accept N` in a terminal. When the owner says "you can accept it", run it.
From F31's and F75's reviews: an ADR is accepted from the dashboard now (the `accept_adr` request), as the line's own "the planning room will do the same in its UI" foresaw.

## Tickets

> Remember (softfield): **A milestone key is unique per project only:** every lookup by key carries its project, and a card is stored by its short key in lower case (`f304`), never "F1".
From F108's and F279's reviews.

> Remember (softfield): **A new request kind that carries the owner's words** joins `owners_words` and `_WORKED` when it is made, or its refusals reach no desk.
From F122's review (no ticket owned it).

## The local model

> Change (you): **The local model's trade-offs** (owner, 2026-11-02, F195) → **The local model's trade-offs** (owner, 2026-11-02, F195): slow and good beats fast and bad, unless it's so slow that everything escalates to the lead. Don't ask the owner to close other apps to free GPU memory, and vision stays on: they use it for other things. The settings that work on this machine: main Qwen, context about 130k (130,304 since 3 Nov), KV cache on the GPU at Q8; KV in system memory gave 2 tokens a second at 99k. Leave them until there's a problem.
From F195's thread (its question 2, still open: "the loaded cap reads 130,304 … your notes still say about 97k") and F242's, F321's and F327's reviews (attempts filling 130k). Keep it if you raised the context; drop it if you didn't, and the lead looks into why it changed.

## Product

> Forget (softfield): **Product work is on hold**
From F122's, F239's and F360's reviews: you now start product projects from the Projects page and run their apps from it, so product work is under way.

> Change (softfield): **Reordering is drag, then one send** → **Reordering is drag, then one send** (owner, 2026-10-13): no ↑ ↓ arrows. The owner moves things freely, presses send once, and the runner picks the new order up later (F15, F123).
From F15's review (one of its lead tickets removed the arrows) and F123's (the Projects page drags the same way); the line still says the owner "plans to remove them".

## For the shipped instructions

Craft every owner needs. Each line is a plant idea for a Softfield card that changes `lead.md` or `task-writing.md`, not a memory line.

> In lead.md's replan rule, put a replan ticket right after the base of any chain of move tickets, not only after three lead tickets: F290's, after its first two moves, corrected five later tickets before they ran.
From F290's review.

> Add a pre-flight check that every decision of a card, and every item of an ADR it cites, is named by one of its tickets, so nothing falls between two tickets.
From F286's, F106's and F19's reviews (a sentence of ADR item 4 between two tickets; F106's D4 with no ticket; F19's headline carved out as "the lead's" and never written).

> In task-writing.md: a plan that changes or removes a rule, a role or a constant starts by searching for the rule's own words and its literal values, and lists every place they appear, the docs and the lead's instructions included.
From F264's, F282's, F294's and F312's reviews (the review found the places the plan missed each time).

> In task-writing.md: a ticket that changes what a stored field, a clock or a state means names every reader and writer of it in Context, the prompts among them, and what reads its absence.
From F31's, F187's and F219's reviews.

> In lead.md's Plan: a plan step that isn't a ticket (a setting on this machine, a probe that needs the owner's login) is written from the start as a "Your check" line of the card's Done when, so someone owns it.
From F294's review (the `[roles] last-attempt` switch was never set) and F169's (the `claude -p` probe).

> In lead.md's Plan: check an ADR's words about a state against the code that sets it, and list the contents of any real folder a card names, before writing the tickets.
From F162's review (`restart` meant something else in the code) and F309's (a leftover database beside the real file).

> In lead.md's Escalations: check a fix against the incident's whole chain of jobs (a direction queues a last attempt and an escalation behind it), not only the first job.
From F235's review.

> In task-writing.md: a ticket that changes where or how the checks run gets one run of the suite on the new code inside its own job, since its gate still runs on the old runner.
From F305's review (a red suite merged that way).

> In task-writing.md: a refactor ticket asks for a structural check that fails before the change, never a new test of unchanged behaviour, which tests-fail-on-main refuses.
From F318's review.

> In task-writing.md: a ticket that deletes CSS names each selector to delete, and one that keeps a block "as it is" says to keep its comments too.
From F230's review (a used rule went with the unused ones) and F316's (comments tidied away).

> In lead.md's Review: when the card has a mock-up, compare its CSS rules with the build's line by line, not only the pictures.
From F283's review (the checkpoint missed a missing fill).

> In lead.md's Review: when a test is there to guard a behaviour, break that behaviour once and check that the test fails.
From F347's, F352's and F71's reviews (an event on a detached element, a test that pressed the wrong button, and a wait inside another hold all passed for the wrong reason).

> Start a lead job afresh rather than resume its session when the session parked at a Claude limit after a long run: f290-01 cost $10.76 for 9 minutes resuming 100 steps and 20M cached tokens.
From F290's review.

## For the developers' notes

For the lead to place, in the package's `developer.md` or Softfield's `.softfield/developer.md`, within their 15 notes, or as a check.
- When you move a block, change nothing else inside it: F227's moved block hid a swapped count that the edited tests didn't cover. (F227's review)
- A mock-up's sample values are a picture, never rules: F284's developer copied `data-tail="duck"` into the code. (F284's review)
- A test that something "leaves X out" puts X in its fixture first: F124's paused project had no tickets, so its test passed either way. (F124's review)
- A test of a race asserts inside the window the race opens, not after it settles: F28's stale-poll tests waited two polls and passed without the fix. (F28's review)
- A refactor keeps the comments of the code it moves unless the ticket says otherwise. (F316's review)
- A Done-when line about what must stay the same (the wide screen, the other page) gets its own test, like the lines about what changes. (F188's and F320's reviews)
