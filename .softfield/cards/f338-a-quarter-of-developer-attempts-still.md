# Milestone F338: Developer attempts lose what they read when big files fill the window

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-03. Base: git tag `f338-a-quarter-of-developer-attempts-still-start`. Report: [`.softfield/reviews/f338-a-quarter-of-developer-attempts-still.md`](../reviews/f338-a-quarter-of-developer-attempts-still.md).
> Planted by the owner on 2026-12-01.

## Notes
a quarter of developer attempts still stop with no edit after 20 minutes, and none of the ones given more time since F208 made an edit; find out what they spend those 20 minutes reading (f327-01 went through 392k tokens in 7 steps on a difficulty-2 ticket) -- what would be the good solution

## What we know (lead, 2026-12-02; jobs table since 2026-11-18, the attempts' streams)
- **43 of 183 local attempts since F208 (23%) stopped with no edit.** Their prompts peaked at 96,500 tokens on average, against 78,800 for the attempts that passed; 22 of the 43 went over 100,000, with the window at 130,304.
- **The 7 that F208 let run to minute 35 made no edit**, as the owner saw: f201-01, bug-03 twice, f124-04, f256-02, m8-13b, f279-14. F208 D3 said what to do then: back to a plain stop at 20.
- **36 of the 43 were reading, not thinking:** 1,200 to 2,600 tokens written in 20 minutes, in 7 to 17 steps. The other 7 wrote 7,000 to 32,000 tokens in 2 to 5 steps (long thoughts); none of them edited either.
- **f327-01, step by step (attempt 1).** Step 1 read seven files whole at once: the card, the mock-up, `milestones.py` (1,212 lines), `idea.html`, `dashboard.css`, `test_milestones.py` and `test_thread.py` (both cut at 50 KB). Step 2's prompt was 100,277 tokens and took 345 seconds to read before the model wrote a word. Step 2 read four more whole files (`test_thread.py` and `test_milestones.py` from where they were cut, `conftest.py`, `test_planning.py`), about 48,000 more tokens, past the window. From step 3 the prompt shrank: 83,751, then 20,529, then about 57,000 each. The model read the card and the mock-up again in step 3, `milestones.py`, `idea.html` and `dashboard.css` again in steps 4 and 6, `test_thread.py` a fourth time in step 7: its thinking says "Let me continue reading test_thread.py" at each step. 1,377 tokens written in 21 minutes.
- **Why each step took about three minutes:** a step's prompt only reuses LM Studio's cache when it starts the same as the last one. Once the window is cut, every prompt is different, so each step reads its whole 55,000 to 85,000 tokens again, at about 300 a second. Seven steps make 20 minutes. This is the cache miss F208 saw (`f_keep = 0.094`) and couldn't explain.
- **The same shape elsewhere:** f194-01 read ten files in two steps, reached 130,133 tokens in step 3 (the window), fell to 23,797 and read the card, the mock-up and `dashboard.css` again. f199-05: 104,180, then 63,999, then about 60,000 a step.
- **What cuts the window** (OpenCode trimming old tool results, or LM Studio dropping the middle of a prompt that doesn't fit) isn't in the stream. The fix below doesn't depend on it.
- **What the developer is told:** nothing about reading in parts. The ticket named the functions (`review_ideas`, `idea_vals`); the retry said "Make one small edit at a time, starting now"; attempt 2 read the same seven files whole again. `.softfield/developer.md` note 12 ("first edit within ten steps") didn't help either.
- Not "the tickets are too big" (F93 D4): f327-01 is difficulty 2 and three files. The files are: `test_milestones.py` 3,196 lines, `test_thread.py` 2,336, `dashboard.css` 1,904, `conftest.py` 1,606. F143, Split test_planning.py by page, is already queued for one of them.

## Outcome
A developer attempt reads the big files a ticket names in parts, guided by a map of where the named things are, and keeps what it read. An attempt that loses its reading anyway is stopped as soon as it happens, minutes in, and its retry is told which files to read in parts. The 35-minute finish F208 added goes. Fewer than one in ten local attempts ends with no edit.

## Done when
- a developer ticket whose files include one over 400 lines gets, in its prompt, each such file's length and the line of each function, class or test its Context names, and the rule to read those files in parts
- an attempt whose prompt shrinks before its first edit is stopped at the end of that step, "stopped: lost what it read", and its retry names the files it read whole
- an attempt with no edit at minute 20 is stopped then, as before F208
- at the factory's periodic review (F59), no-edit stops are under 10% of local attempts (23% today)

## Decisions
- **D1. The plain stop at 20 comes back** (ticket 01; F208 D3's own rule, and the removal this plan carries). `NO_EDIT_LIMIT` and `steps_at_limit` in `runner/local_model.py` go; `stuck` stops at `NO_EDIT_AFTER` with no edit, as before F208. F208 D2 stays: a stopped attempt keeps its thinking.
- **D2. A stop when the window is cut** (ticket 02). A step's prompt only grows in a session, so a step whose prompt (`input` of its `step_finish`) is under 80% of the largest earlier one has lost part of what it read. Before the first edit, `stuck` stops the attempt then, with `STOP_LOST = "stopped: lost what it read"`, a third member of `STOP_REASONS`. After the first edit it doesn't: the work is in the files. The retry's stopped output (`STOPPED_OUTPUT` in `runner/developer_job.py`) for this reason names the files the attempt read whole (a `read` with no `offset` or `limit` whose `totalLines` is over 400), with their lengths, and says: "read only the parts you need: Grep for a name, then Read with offset and limit". Builds on `stuck` and the stopped gate; adds no table, setting or job kind.
- **D3. A map of the big files in the prompt** (ticket 03). For each path in the ticket's `files:` and `tests:` that exists and is over 400 lines, the runner adds a line to the developer's prompt, just before the finish line: the path, its length, and the line of each backticked name in Context found in it as `def name`, `class name` or `async def name`. Under the lines, one sentence: "These files are long: Grep for what you need and Read it with offset and limit, 200 lines at a time; reading them whole fills your room and what you read first is lost." Built in `runner/prompts.py` beside `LOCAL`, from the parsed ticket. Plus one note in `runner/instructions/developer.md` saying the same for files the ticket doesn't name (it has 10 of its 15).
- **D4. Not here.** No change to LM Studio or the window (the owner's settings), nor to OpenCode's config: reading less fixes either cause. Splitting `test_milestones.py`, `test_thread.py` and `conftest.py` like F143 is a card of its own if the map isn't enough. The weekly report already counts stops by reason (F59), so the 10% is read there.
- No ADR: stops and their words are timeouts, tuned freely (F93 D1, F208 D1); the prompt and the package's developer notes are the lead's.

## Tickets
| # | Id | Who | Difficulty | After | What |
|---|----|-----|------------|-------|------|
| 01 | plain-stop-at-20 | lead | 1 | – | D1: the 35-minute finish goes. Lead: `runner/**` is protected |
| 02 | stop-when-reading-is-lost | lead | 4 | 01 | D2: the stop, and a retry that names the whole reads |
| 03 | map-of-big-files | lead | 4 | – | D3: the map in the prompt, the developer note |
