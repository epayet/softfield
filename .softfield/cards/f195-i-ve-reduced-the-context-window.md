# Milestone F195: Why the local model fails, and a clogged model says so

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-11-02.

## Notes
I've reduced the context window size recently due to hardware limiation for Qwen. How are models doing on that for projects? How is that changing with project getting bigger. It'll be good to include in reports. I keep being suggested to do bug-48 to skip when local model takes too long and fails, I'm more interested in knowing why it's failing, seems like the local model is not doing well atm

## What we found (terminal session, 2026-11-02)
- **The collapse is speed, not skill.** Writing fell from 24 tokens a second (28 Oct) to 3.8 (29 Oct) and 1.7 (30 Oct), reading from 145 to 75. 35 of 38 attempts on the 29th stopped at the 20-minute limit, with peak context far under the cap.
- **The cause is GPU memory.** Today Qwen doesn't load at all: `cudaMalloc failed: out of memory`, allocating 861 MB, with 4 GB of the 8 GB free before it started. With no model loaded, the desktop holds 1.7 GB (fractional scaling draws about 26.5 million pixels for 12 million real ones), remote desktop 0.5 to 0.9 GB and Chrome 0.5 to 0.7 GB. The owner's new screens fit the date.
- **27 Oct's 0 of 13 is the other thing, project size:** normal speed, but attempts peaked at up to 183,785 of the 183,808 token cap on Softfield's big files. Before the slowdown Qwen passed 53 of 60 on Travel Companion and 54 of 127 on Softfield.

## The fix that worked (2026-11-02, with the owner)
Main Qwen with vision, context 97,536, KV cache on the GPU at Q8, and the owner's display changes (Xorg 1.7 GB to 1.4 GB). Writing 25 to 30 tokens a second, reading about 320, up to 67k tokens. Free GPU memory is thin, 145 to 275 MB, and the vision part hit a 248 MB allocation error at load; the owner accepts this until there's a problem. KV in system memory loaded but wrote at 7.5 tokens a second at 8k and 2.0 at 99k: ruled out. The owner keeps vision and won't close other apps to free memory.

## What real tickets showed since (checked 2026-11-04)
- **At 97,536 (2 Nov):** f187-02 failed 3 of 3 attempts, the first two reaching 97,209 and 97,318.
- **The engine crash (3 Nov, 00:09):** it crashed on GPU memory, and LM Studio answered the next warm-up with `500 Channel Error`, words that don't mention memory. All three projects' runs stopped. `f70c0845` keeps the runner up: the failed warm-up is logged and the attempt goes ahead and fails by itself, which costs an attempt. This card replaces that with a hold.
- **At 130,304 (3 Nov from 11:06):** 4 of 13 attempts passed, all on Softfield: 4 tickets through, 2 failed all three attempts, 1 still open. Four attempts reached 129,111 or more of the cap, and four hit the 75-minute limit. The speed trouble is gone; big tickets against the cap are what's left.
- **Two stops the warm-up can't explain (3 Nov, 13:39 and 14:34):** each spent its last 12 and 16 minutes in one model request and ended at the 20-minute no-edit limit. The next attempt on f170-05, moments later, passed. A short reading before the attempt wouldn't have seen them. The cause is unknown; D5 counts them.

## What f350-01 showed (5 Dec, checked 2026-12-08)
- **It really was the model, and mostly its reading.** From `opencode-1.jsonl`'s step times: the first answer came 4.8 minutes after the start, for 15.5k tokens of prompt (about 54 a second); the second step waited 10.4 minutes for 31k (about 50 a second, nothing read from cache); it then wrote 275 tokens in 32 seconds (8.5 a second). Normal then was about 320 reading and 25 writing. Attempts 2 and 3 went the same way, and so did f327-01's three on 1 Dec.
- **The "1 token a second" is the job's total.** 503 tokens over 20 minutes folds the reading in; the jobs table keeps only totals and start and end, so that is all it can say. The speeds themselves are in every local attempt's OpenCode log, nothing needed from LM Studio.
- **D1's reading alone wouldn't have caught it.** Writing at 8.5 against 25 is just above a third; reading at a sixth of normal is the signal. A check before the attempt can also miss a slowdown that starts during it (3 Nov's two stops).
- **Why that afternoon:** not known. Nothing recorded the GPU's memory; D3 keeps it next time.

## Outcome
- When the local model is slow or won't answer, its tickets wait, it checks again by itself and goes on, and no attempt or Claude is spent on it. Lead tickets carry on.
- An attempt that turns slow while it runs is stopped within a few minutes, not at minute 20, and isn't counted (D7).
- A strip under the top bar and the floor say what's clogged and why, in plain words, and tapping says what to do.
- `softfield report` has a local-model section: pass rate, speed (D5), stops with no edit, and peak context against the cap, by project and week.

Mock-up: [`f195-mockup/clogged.html`](f195-mockup/clogged.html).

## Before and after
- `/`

## Decisions
- **D1 Measure after the warm-up.** `warmup` stays as it is (`runner/bench.py` uses it too). A new `measure_speed` in `runner/local_model.py` sends a prompt of about 4,000 tokens that starts with a fresh nonce (so LM Studio's prompt cache can't answer it) and asks for about 64 tokens back. It returns reading speed (prompt tokens over the time to the first token) and writing speed, from LM Studio's own `stats` on `/api/v0/chat/completions` (`time_to_first_token`, `tokens_per_second`), else from the wall clock of a streamed answer. Either speed below a third of its normal makes the reading clogged (2026-12-08: f350-01 read at a sixth of normal but wrote at just over a third). Each model's normal is the median of its last 20 good readings. A reading below a third of normal, or a warm-up that fails, is "clogged". A clogged reading never joins the normal, and with fewer than three good readings only a failure holds anything. A third, not a quarter: the KV-in-system-memory test wrote at 7.5 tokens a second at 8k of context, against a normal of 25 to 30, and at 2.0 at 99k. A short reading can still look better than a full context will, so the threshold is a first setting, to check against real tickets. LM Studio's settings are the owner's and are only ever read.
- **D2 Wait and retry (owner, 2026-11-02).** Tickets the router would send to a local agent wait; lead tickets and tickets for a cloud agent don't. It replaces bug-48, which only reacted after tickets had failed twice. It checks at two places:
  - **At the pick.** `waits_for_local(s, ready)` sits beside `waits_for_main` in `runner/developer_job.py` (moved there from `runner/loop.py`, checked 2026-12-08), its ids join the set `_next_task` skips in `runner/loop.py`, and `_idle_line` names them ("N tickets wait for the local model").
  - **Before every attempt,** at the top of `run_task`'s attempt loop, ahead of any direction. 29 Oct's cost came from attempts 2 and 3, which run with no pick between them. A clog here hands the ticket back as it is: its attempt isn't counted, its branch stays, and no direction or escalation is queued. It replaces the "attempt goes ahead" of `f70c0845`.
  - **Every 5 minutes while clogged,** not at each pick: an idle runner picks every 5 seconds, and each try at a model that won't load fights for the GPU. A healthy model is measured only before a local attempt. Three projects share the reading: the model is the machine's, not a project's.
- **D3 The why comes from the machine.** `nvidia-smi`'s memory by process, read-only, kept with a clogged reading. "Out of memory" is said only when a failed warm-up's error text says it; any other failure shows its own words ("Channel Error"). A load that works holds nothing, even if its log has a memory error: the vision part logs one today. On a machine without `nvidia-smi`, the panel leaves that part out.
- **D4 A clog is a state of the line, not a desk item:** it clears by itself. `metrics.py` owns one new table, `local_readings` (at, model, read_per_s, write_per_s, read_normal, write_normal, clogged, error, gpu, ticket: the attempt D7 stopped, else empty), with no project. The dashboard reads the latest row, and only while a run is live: a stopped factory shows Stopped, not a clog.
- **D5 The report keeps its speeds apart.** Tokens over a job's whole time also counts reading and tools, and leaves out a stopped attempt's unfinished last step: 28 Oct gives 5.5 a second on the day the model wrote at 24, and f350-01 gives "1 a second" (2026-12-08). So no speed is worked out from job time. Each local job keeps its own reading and writing speed, from its log's steps (D7's `step_speeds`), in two new `jobs` columns, `read_per_s` and `write_per_s`; the report shows both by project and week from them, beside D1's readings by week. Jobs from before the columns are filled from their logs where the logs are still on disk, and show nothing where they aren't. It also counts attempts stopped with no edit after 20 minutes, and those D7 stopped as slow.
- **D7 Watch the speed during the attempt** (owner, F367, 2026-12-08). `step_speeds(lines)` in `runner/local_model.py` reads the OpenCode stream: for each finished step, reading speed is its prompt tokens not read from cache over the wait between the previous step's end (its last tool part) and the step's start, and writing speed is its output tokens over the step's own time. A new `STOP_SLOW` ("stopped: model slow") joins `STOP_REASONS` in `stuck`: from minute 3 on, when the finished steps' reading or writing speed is below a third of D1's normal, or when one step has waited longer than its prompt would take at a third of normal reading speed. The runner treats `STOP_SLOW` as a clog found before the attempt (D2): the attempt isn't counted, the branch stays, no direction or escalation, a `local_readings` row with both speeds and the ticket, and the hold begins. With fewer than three good readings in D1's normal, it never stops. It builds on `stuck` and `run_opencode`'s tick, which already stop an attempt for three reasons; the 20-minute no-edit stop stays, for a model that is fast but lost. Nothing becomes removable: f195-01 already removes `f70c0845`'s "attempt goes ahead".
- **D6 Its own row in the top bar.** The bar's status keeps saying what runs, because a lead ticket can run through a clog, and on a phone its words are hidden. So a clog is a strip in `header.bar` under the hazard stripe, as drawn in the mock-up, refreshed by the `/live` partial like `bar_status.html`. On the floor it is a field of its own, `local_clog` beside `wait`, because `_wait` holds one clog at a time and is None while the lead works.

## Tickets
| # | Ticket | Who | What |
|---|---|---|---|
| 01 | local-model-speed | L | D1, D2, D3, D4: measure, hold, resume |
| 04 | slow-attempt-stops | L | D7: watch the speed during the attempt, and each job's two speeds (D5's columns) |
| 02 | clogged-on-the-dashboard | L | D6: the strip and the floor, as in the mock-up |
| 03 | local-model-in-the-report | L | D5: the report's section |
