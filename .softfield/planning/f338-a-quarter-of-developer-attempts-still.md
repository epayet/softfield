# F338: Developer attempts lose what they read when big files fill the window

The planning thread behind F338's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-01 22:25

> a quarter of developer attempts still stop with no edit after 20 minutes, and none of the ones given more time since F208 made an edit; find out what they spend those 20 minutes reading (f327-01 went through 392k tokens in 7 steps on a difficulty-2 ticket) -- what would be the good solution

## The lead, 2026-12-02 03:26

> I read what the stopped attempts were doing and drafted a plan with three lead tickets. They pass the ticket check.
>
> 1. **What f327-01 spent its 20 minutes on**: Mostly reading the same files over and over. In its first step it read seven files whole: the card, the mock-up, milestones.py (1,212 lines), idea.html, dashboard.css, test_milestones.py and test_thread.py. Its second step's prompt was 100,277 tokens, and the model read for almost six minutes before writing a word. It then read four more large test files whole and went past its 130k window. After that the prompt shrank: 84k, then 21k, then about 57k. Its thinking says "Let me continue reading test_thread.py" step after step. It read the card and the mock-up twice, milestones.py three times and test_thread.py four times. In 21 minutes it wrote 1,377 tokens, so the time went on reading, not thinking. The other two attempts did the same thing after being told "make one small edit at a time, starting now".
>    Action: None. This is written up in the card's "What we know".
> 2. **Why each step takes about 3 minutes**: Since F208 landed (18 Nov), 43 of 183 local attempts (23%) stopped with no edit. Their prompts peaked at 96,500 tokens on average, against 78,800 for attempts that passed, and 22 of the 43 went over 100,000. Once the window is cut, each step's prompt starts differently from the last one, so LM Studio can't reuse its cache. Every step then reads its whole 55k to 85k tokens again at about 300 a second, and seven steps make 20 minutes. This explains the cache misses F208 saw and couldn't explain. f194-01 (hit 130,133, then fell to 23,797) and f199-05 have the same shape. The streams don't show what does the cutting: OpenCode trimming old tool results, or LM Studio dropping the middle of a prompt that doesn't fit. The fix doesn't depend on which.
>    Action: None.
> 3. **Extra time until minute 35 goes**: You're right: the 7 attempts F208 let run to minute 35 made no edit. F208 D3 already said that in this case we go back to a plain stop at 20. That gives back up to 15 minutes of GPU time per stopped attempt. A stopped attempt still keeps its saved thinking (F208 D2).
>    Action: Ticket f338-01, plain-stop-at-20 (lead, difficulty 1). This is the removal this plan carries.
> 4. **The good solution: read big files in parts, with a map**: Nothing tells the developer to read in parts, and it reads 1,200 to 3,200-line files whole. Four of them fill the window. The ticket already named review_ideas and idea_vals. For each file over 400 lines in a ticket's files and tests, the runner will add one line to the prompt: the file's length and the line number of each function or class the Context names. Under the lines: Grep, then Read 200 lines at a time with offset and limit. It goes before the finish line, so the finish line stays last. A note in the package's developer notes says the same for files the ticket doesn't name. Unlike note 12 ("first edit within ten steps"), this tells it exactly where to look, so it doesn't depend on the model planning well.
>    Action: Ticket f338-03, map-of-big-files (lead, difficulty 4).
> 5. **Backstop: stop as soon as the reading is lost**: In one session a prompt only ever grows. So if a step's prompt drops below 80% of the largest earlier one before the first edit, the attempt has lost what it read. We stop it there with "stopped: lost what it read". f327-01 would have stopped at about minute 8 instead of 21. The retry then gets a list of the files it read whole, with their lengths, and is told to read only the parts it needs. Today it gets a generic hint. After the first edit this stop doesn't apply, because the work is in the files.
>    Action: Ticket f338-02, stop-when-reading-is-lost (lead, difficulty 4), after f338-01. Both change the same stop function.
> 6. **I disagree that this means the tickets are too big**: F93 D4 said that above a quarter, the tickets are too big and it's a planning fix. The data says otherwise: f327-01 is difficulty 2 with three files. What's too big is the files it touches: test_milestones.py has 3,196 lines, test_thread.py 2,336, dashboard.css 1,904 and conftest.py 1,606. Smaller tickets would read the same files. I also don't recommend a bigger window or new LM Studio settings: those are yours, and they'd only move the limit.
>    Action: None. The plan fixes how the files are read, not how tickets are sized.
> 7. **Splitting the big test files: later, only if needed**: F143, Split test_planning.py by page, is already queued for one of these files. Splitting test_milestones.py, test_thread.py and conftest.py the same way would also help. It's a lot of churn, though, and the map may be enough. Text to plant if you want it kept: "Split tests/factory_dashboard/test_milestones.py, test_thread.py and conftest.py by page, as F143 does for test_planning.py, if F338's map of big files still leaves no-edit stops above 10%."
>    Action: Planting it is up to you. I'd wait for the F59 review figure.
> 8. **How we'll know**: No-edit stops are at 23% of local attempts today. The target is under 10%, read at the factory's periodic review (F59, Periodic review of the factory), which already counts stops by reason. This also answers part of F195 (I've reduced the context window…): as the project grows, the developer's reading fills the window. F195's reports and its slow-or-won't-load waiting stay on that card.
>    Action: None.
>
> Proposals:
> - F338: read big files in parts, stop when reading is lost, plain stop at 20 (plan)
