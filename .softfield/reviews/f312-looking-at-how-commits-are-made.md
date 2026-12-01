# Review: F312, Tidier commit messages, with the owner as author and true co-authors

- **Status:** done, signed off by the owner on 2026-12-01.

**Status:** review done after round 1: ready for your sign-off. The review fixed its four findings itself (all in protected runner code) and reported two nits.

### 1. What changed
- On GitHub, every commit the factory makes is now yours, with no grey "Softfield runner" or "Softfield local model" author. The agent that did the work is a co-author: Claude (with its profile) for lead jobs, Copilot for its stand-ins, the local model by its name.
- Subjects are short and plain: `F124 signed off`, `F312 planted`, `ADR 55 accepted`, `review F305 round 1`, with no "by the owner", "by the lead", "(by Claude)" or "standing in for Claude".
- A ticket's merge reads `F305: temp files in memory`, then the goal and one line on how it went, wrapped at 72. The `Changed:` file list and `Defined by:` line are gone; git already shows the files.
- Your old history isn't rewritten: the checks that read old subjects (ADR 0's acceptance, a review's last round) accept both forms.

### 2. How to test it yourself
1. Plant an idea on the Planning room. On GitHub, its commit `F… planted` shows you as the author, with no co-author.
2. After the runner's next merge, open that commit on GitHub: the subject is the card key and the ticket's name, and the co-author avatar under it is Claude's (or Copilot's), clickable.
3. Read its message: the goal, one line like "1 attempt; model 2.0 min, gates 7 s; …", the `Spec:` line, and no list of files.
4. Sign off this milestone from its page: the commit reads `F312 signed off`.

### 3. Done when, as of now
- **Met:** D1, plain subjects: short upper-case keys, no "by …" wording, cut at a word with no "…" (tested for each subject the runner writes).
- **Met:** D2, a ticket's merge: subject from the key and slug, wrapped goal, how it went, `Spec:`, no file list (tested; `softfield commits` still finds merges by their trailers).
- **Met:** D3, who: the owner authors every commit, the agent is a `Co-Authored-By:` line, `co_author` overrides it per agent (tested). The live log has no co-authored commit yet: this run's commits came from the code before it was merged.
- **Your check:** the co-author shows as Claude's and Copilot's profiles on GitHub after your next push.

### 5. Decisions made along the way
- **A bug ticket's merge keeps its number: `BUG 51: no page shows escaped html`.** The bugs card has no key of its own, so "BUG:" alone would name every bug the same. *The review, on f312-02.*
- **A new project's first commit is yours too.** `softfield init` and Start a project still wrote it as "Softfield runner"; they now use your git identity like everything else. *The review, on f312-03.*
- **No 50-character target for subjects, only the 72 limit.** D1 asked for 50 "where it can"; only 72 is enforced. The review left it so: ticket subjects come out short anyway, and a second limit would cut more names. *f312-01 and f312-02, kept by the review.*
- **A Copilot pre-review reads `pre-review of F305 (by copilot-auto)`.** Like its checkpoint, without "while Claude is out". *The review, on f312-01.*

### 6. What next
- **Factory:**
  - > Simpler: in `runner/requests.py`, `_drop_seed` and `_reject` repeat the same remove, commit and restore-on-failure block: merge them into one helper beside `_commit_files` (about 12 lines).
  - > The milestone's review report could list the co-authors of its commits (Claude Opus, Claude Sonnet, the local model, Copilot) with how many each, read from the `Co-Authored-By:` lines, so I see who built what at a glance.

### 8. How the work went
- f312-03 removed the runner's author constant everywhere it was imported, but two commits in `runner/setup.py` wrote the same identity by hand and kept it. When a change retires a value, grep for its literal too, not only its name.

<!-- runner report -->
<!-- /runner report -->
