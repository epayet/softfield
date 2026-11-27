# F312: Tidier commit messages, with the owner as author and true co-authors

The planning thread behind F312's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-26 09:13

> Looking at how commits are made, i'd like to tidy a bit the commit messages. why is 'F124-PAUSE-ONE-PROJECT-FROM-THE-PROJECTS signed off by the owner' upper case? -- no need for 'by the owner' jst something like signed off is enough, same for planted. -- by copliot-auto is fine no need for 'standing in for claude' -- commits should follow good commit message convention with a limit on title characters and message characters, in most cases the title of the ticket might be enough and then more details in the message -- this part is useless on commit messages, the diff is something you can get from git, not the message: Changed:
>   .softfield/developer.md                    +1 -1
>   factory_dashboard/templates/projects.html  +23 -4
>   tests/factory_dashboard/test_projects.py   +83 -0 -- on github there's a lot of softfield runner co-authored. sometimes it's claude, sometimes it's the runner and sometimes it's my local agent? i wonder how to make the co-author more accurate and also when i do commits with claude it attributes them to claude and they have a whole github profile and everything, but softfield runner doesn't so it's just a non-clikcable grey profile co authored with me. all of it should stay co-authored with me, i just wonder how to make more accurate and interesting

## The lead, 2026-11-26 12:18

> I've drafted a plan for F312 with three lead tickets. Your one open question is the last point: whether the runner gets a GitHub account of its own.
>
> 1. **Why the sign-off subject was in capitals**: The sign-off code in `runner/owner.py` puts the card's whole long name in capitals. Every other commit uses the short card key (F312), so this was a slip.
>    Action: f312-01 makes it `F124 signed off`.
> 2. **Shorter subjects: 'F312 planted', 'F124 signed off'**: Agreed, and I'd go further than 'by the owner'. 'by the lead', '(by Claude)' and 'standing in for Claude' go too. Once point 5 is built, the GitHub author and co-author show who did it, so the words only repeat it. A copilot checkpoint reads `checkpoint after f199-04-map-taps (by copilot-auto)`. Two places in the code search old history for exact subjects (setup's 'ADR 0 accepted' check, and finding where a review left off). Both will accept the old and the new wording, because history is never rewritten.
>    Action: f312-01.
> 3. **A ticket's merge follows commit conventions**: Today the subject is the full ticket id plus the goal, cut with '…' at 72 characters. Proposed: `F305: temp files in memory`, which is the card key plus the ticket's short name. That is under 50 characters most of the time, never over 72, and cut at a word. The body is wrapped at 72 characters and holds the whole goal, one line on how it went (attempts, minutes, tokens) and the ticket's file. The full ticket id stays in the `Task:` line at the end of the commit, which is what the review and `softfield commits` read, so nothing loses track of it.
>    Action: f312-02.
> 4. **The 'Changed:' list goes**: Agreed: `git show --stat` gives the same list, and it made every merge 6–10 lines longer. The 'Defined by:' line goes too, for the same reason (the ticket's file names its tests).
>    Action: f312-02.
> 5. **Why the grey profile, and why it's wrong both ways**: The grey profile is the commit's author. The runner writes some commits as 'Softfield runner' or 'Softfield local model', which have no GitHub account, and you are only the committer. That's why you see 'Softfield runner and epayet'. It is also wrong both ways. Your own acts (planted, approved) are written as the runner's. Claude's headless work (lead tickets, reviews, names) is written as yours, with no Claude co-author, so GitHub never shows Claude for it. And the copilot checkpoint shows as 'Softfield runner'.
>    Action: Point 6 fixes it.
> 6. **You author everything; whoever helped is the co-author**: You become the author of every commit. The agent that actually ran the job is added as a co-author line at the end of the message, the way Claude Code does in a terminal. For Claude it is `Claude Opus <noreply@anthropic.com>`: GitHub links co-authors by email, so it shows the real Claude profile, and naming the model makes it more interesting. For Copilot it is `Copilot <198982749+Copilot@users.noreply.github.com>`, the address Copilot's own commits use, so it shows Copilot's profile (sources: https://github.blog/changelog/2026-03-20-trace-any-copilot-coding-agent-commit-to-its-session-logs and https://discuss.python.org/t/cla-bot-and-ai-agents/106635). Our checkpoints come from the Copilot command-line tool rather than that coding agent, but it is still Copilot, and that profile is the nearest true one. A local model has no account anywhere, so it stays grey. It is at least named: `qwen/qwen3.6-35b-a3b (local)`. Any agent can set `co_author` in its settings to override its line. The existing `Agent:` and `Task:` lines stay as they are, because the factory's own tools read them.
>    Action: f312-03. This also removes the two runner author names (ADR 52 item 5).
> 7. **Should the runner get a GitHub account?**: With point 6, your requests (planted, signed off, the board's order) and the runner's own records (session reports, verdicts) are just yours, with no co-author. That is accurate, since the runner is your tool, like git itself. If you'd like the runner to appear with a clickable profile, you could create a free GitHub machine account (say `softfield-runner`) with the factory plate as its avatar. Its no-reply address would then go into a setting. I recommend no account: it adds an account to look after, and a co-author line on every bookkeeping commit would only add noise.
>    Action: Choose: (a) no runner co-author (recommended, as drafted); (b) you create the account and I add one setting for it to f312-03.
> 8. **No ADR needed**: ADR 00 A4's rule, that every automated commit says who made it, stays true: the co-author lines make it say so more accurately. Only the commit format and the table in `docs/workflow.md` change, and the tickets update that table. All three are lead tickets because `runner/` is protected. They run in order, so they don't edit the same files at once. They are new tickets, so nothing in the queue changes and there's no need to pause the factory. f299-01 (which runs earlier) says its commit stays 'planted by the owner'; f312-01 changes that subject and its test after it.
>    Action: Nothing.
>
> Proposals:
> - F312: plain commit subjects, short merge messages, true co-authors (plan)
