# Milestone F195: A slow local model stops its attempt, holds its tickets and says why

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-11-02.

## Notes
I've reduced the context window size recently due to hardware limiation for Qwen. How are models doing on that for projects? How is that changing with project getting bigger. It'll be good to include in reports. I keep being suggested to do bug-48 to skip when local model takes too long and fails, I'm more interested in knowing why it's failing, seems like the local model is not doing well atm

### From F212: Bring back F195's tickets: when the local model is slow or… (merged by the lead on 2026-11-04)
Bring back F195's tickets: when the local model is slow or won't load, its tickets wait and it checks again at each pick, and the top bar says why. The drafts and mock-up are on plan/f195; bug-48 was deleted because this replaced it. Check them against main before reusing them.

### From F367: When a local attempt writes under about 1 token a second… (merged by the lead on 2026-12-08)
When a local attempt writes under about 1 token a second (f350-01 wrote 503 tokens in 20 minutes on 5 Dec, against about 15 a second today), stop it early, record "model slow" with the speed, and hold the developer tickets until the speed is back, instead of spending three attempts and an escalation on a ticket that was fine. From F350's review. -- edit: is that what really happened? Do we have metrics on token per second without looking at LM studio?

What was said on F367's thread:
The owner asked for slow local attempts to be stopped early and their tickets held, then asked whether f350-01 really went that way and whether the speed can be measured without opening LM Studio. What the lead found before the merge: yes, it can. Every local attempt's OpenCode log (opencode-N.jsonl) has a time and a token count on each step, so reading speed and writing speed come apart. On f350-01 (5 Dec), the model wrote about 8 to 11 tokens a second, against about 21 to 25 on f364-01 (8 Dec). Reading was about ten times slower: each step waited 2 to 10 minutes before it started, against 7 to 40 seconds on 8 Dec. So the '1 token a second' in the note is the job's total written tokens over its 20 minutes, with the reading time folded in. The model was really slow, but mostly in reading. f327-01's three attempts on 1 Dec went the same way. Still open: why it was slow that afternoon, and the plan for it on F195.
