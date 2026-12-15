# F388: Keeping a line on the Memory page can never make main fail its tests

The planning thread behind F388's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-10 12:43

> lead suggestion:  Keeping backfill lines on the Memory page made main red for two hours (2026-12-10, 10:18), because two tests in tests/runner/test_memory.py read the live instruction files, and nothing on the desk said main was red. A memory commit should run the tests it can break before it lands, and a red main should show on Needs you at once. -- i'm not sure it should run tests every memory change, that sounds slow but it shouldn't break main for sure

## The lead, 2026-12-14 19:59

> I agree with you: a memory keep shouldn't run the tests. The real cause was the tests, not the keep, so I've drafted one small ticket that fixes them. I'm not proposing a watcher for main.
>
> 1. **Agreed: no test run on each keep**: You're right that it would be slow, and it isn't needed. A keep only changes .softfield/project.md. The runner already treats that file as one that can't break a check, which is why it commits it without running tests. That was only false because two tests in tests/runner/test_memory.py read the live project.md and assumed no backfill line had been kept yet. The fix is to stop those tests reading it. Then that file really can't break main.
>    Action: Ticket f388-01: the backfill tests stop reading the repo's project.md. They keep checking the package's default owner.md and engineering.md, which a keep never writes. Nothing is lost: a line that no longer fits is already refused when you keep it, and the file is left unchanged.
> 2. **"A red main shows on Needs you at once": I'd leave this out**: Between 10:18 and 12:32 no Softfield ticket ran. Only video-game-guide's m11 jobs and planner jobs did, so nothing ran Softfield's tests. The first Softfield ticket would have put "main fails tests" on the desk straight away, because that item already exists. Making it show 'at once' would mean running the whole test suite every time main changes, which is the cost you just turned down. With point 1 done, every way onto main runs the tests (merges, the commit check) except files that really can't break them.
>    Action: Nothing new. Separately, F202 (While main fails its tests, only the ticket that mends it runs) is ready in the queue. It stops other tickets wasting runs while main is red, once a red main has been found.
> 3. **Keep the rule so it doesn't happen again**: The same trap would come back with any test that reads a file you change from the dashboard, such as project.md, the board order or a card.
>    Action: > Remember (engineering): A test never reads a file the owner changes from the dashboard (project.md, the board order, cards); it builds its own copy in a temporary folder.
> 4. **No mock-up**: Nothing on screen changes. The work is one test file, for a developer at difficulty 2. The ticket isn't in a protected path and it passes pre-flight.
>    Action: Nothing.
>
> Proposals:
> - F388: keeping a line on the Memory page can never make main fail its tests (plan)

## The owner, 2026-12-14 23:22

> On point 3: this comment seems relevant to softfield, but it shouldn't go to engineering.md, that file is supposed to be for general engineering taste. something wrong or unclear with instructions on how to manage engineering taste?

## The lead, 2026-12-15 01:34

> You're right: that rule only applies to Softfield, and I put it under engineering by mistake. The instructions are partly to blame. The design that set up these memory files (ADR 59) says engineering taste is "true of any code and nothing to do with Softfield". The instructions I'm given cut that down to "how code should be built", so the second half was lost. I've moved the rule to Softfield's own memory file and added a ticket to fix that wording.
>
> 1. **Yes, the instructions lost a key half**: ADR 59 says the engineering file is for how you like software built, "true of any code and nothing to do with Softfield". But the planner's and the review's instructions only say "how code should be built", and the lead's guide repeats the same short version. The same words are copied in three places. A rule naming project.md, the board order and cards does describe how code is built, so the short version let it through. The mistake was mine, but the wording made it easy to make.
>    Action: Ticket f388-02 (lead, about $0.35): the meaning of the three memory files is written once in runner/prompts.py and used by the planner's and the review's instructions. Engineering will say it is for taste that's true in any project, and that a rule naming one project's files, pages or tools goes under that project. The lead's guide says the same, and a test keeps the copies matching.
> 2. **The rule, moved to Softfield**: It's about Softfield's own setup: project.md, the board order and cards live in this repo, and the runner commits them without running tests.
>    Action: > Remember (softfield): A test never reads a file I change from the dashboard (project.md, the board order, cards); it builds its own copy in a temporary folder.
>
> Proposals:
> - F388: keeping a line on the Memory page can never make main fail its tests (plan)
