# F366: A ticket marked as a refactor skips the "tests fail on main" check

The planning thread behind F366's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-08 07:06

> Let a ticket the planner marks as a refactor skip the "tests fail on main" check, because a move that keeps the page as it was can never fail on main, and M34's ticket was escalated only for that. From M34's review.

## The lead, 2026-12-08 07:15

> I've drafted the plan for F366, but it can't run on its own. Changing a gate and the ticket format needs a rule change the owner accepts (an ADR), so the plan waits for ADR 61. `softfield check-tickets` refuses the ticket for exactly that reason ("relies on ADR 61, still Proposed") and will pass once ADR 61 is accepted.
>
> 1. **What happened on M34, Simpler: stampu/views.py**: Ticket m34-01 moved one rule from `reply_turn` into `_busy` and, as its ticket asked, added a test for a trip reply that loses the race. A move can't change behaviour, so that test passes on main's code too, and the "tests fail on main" check failed it three times: Qwen twice, then Sonnet. Opus then finished it in 90 seconds. In all it cost $0.96 and four hours. Opus got through only because escalations never run that check. The review kept the test ("no fix needed"), so the test was right and the check was wrong for this ticket.
>    Action: ADR 61 and ticket f366-01.
> 2. **This changes a rule, so it needs your Accept first**: The factory's rules say a check or the ticket format changes only with an ADR you accept. I drafted ADR 61, A refactor ticket keeps main's behaviour. The plan can't be approved until you accept it.
>    Action: On the dashboard, accept ADR 61, then approve the plan.
> 3. **A stricter version sounds better but would fail honest moves**: I first wanted the opposite check for refactors: their tests must pass on main. A move breaks main's imports and the names a test fakes, though, so honest moves would fail with an import error, the same waste as M34. So refactors skip the check, every other test still has to pass, and the review reads the change.
>    Action: Recorded in ADR 61 under "Alternatives turned down".
> 4. **The risk, and what limits it**: A ticket marked as a refactor that does change behaviour gets past one check. Four things limit that. Only the planner or the lead can mark a ticket a refactor, never the developer. The ticket must name a test that already exists, so something guards what it keeps. Every other test must still pass. The review reads every change. A card that refactors and changes behaviour gets two tickets, the refactor first.
>    Action: ADR 61 items 1–4.
> 5. **Developers are told their tests should pass on main**: The developer's rules say their tests "must fail without your change". That rule is why M34's attempts fought a test that was right. Rule 6 gains one line for refactor tickets: the tests pass before the change and after it.
>    Action: In ticket f366-01.
> 6. **One ticket for the lead**: Everything it touches is in `runner/`, which is protected, so the lead builds it. One ticket: the new `refactor: true` field, the check skipping it, the existing-test requirement, and the four instruction pages (ticket format, ticket writing, developer rules, docs/workflow.md). It builds on the existing tests-only skip and adds one optional field, so nothing becomes removable.
>    Action: f366-01-refactor-tickets-skip-fail-on-main.
> 7. **No mock-up**: Nothing on any page changes: it's a check and the ticket format.
>    Action: Nothing.
>
> Proposals:
> - ADR 61: A refactor ticket keeps main's behaviour, so its tests may pass on main (adr)
> - F366: one lead ticket, after ADR 61 (plan)

## The lead, 2026-12-08 12:28

> Merged F369 here: The requirement for changes always need a test should be…

## The owner, 2026-12-08 12:28

> From F369, merged here:
> The requirement for changes always need a test should be relaxed a bit sometimes. In refractor only tickets, the tests should not change actually thus is a sign of trust that the code behaviour does not change.
> Also for static websites like video game guide, it may not need tests at all when it's simple and it doesn't have visual tests

## The lead, 2026-12-08 12:33

> I took both halves of your F369 note into ADR 61 and added a second ticket. The plan still waits for you to accept ADR 61: `softfield check-tickets` flags both F366 tickets only because the ADR is still Proposed. The other tickets it flags belong to other cards.
>
> 1. **Refactor tests: keep what they check, allow new safety-net tests**: I agree a refactor that leaves its tests alone is the sign of trust, but "no test changes at all" is too strict in two places. First, a move has to update a test's imports and names, or the test can't even load. Second, M34's new test covered a case no test checked before the move (a trip reply that loses the race), and the review kept it. So the rule I drafted is: a refactor never changes what an existing test checks, only the imports, names or patched paths the move forces, and it may add a new test that locks in today's behaviour. The review reads the test changes for any changed check.
>    Action: ADR 61 items 2 and 9; developer rules 6 and 7 in ticket f366-01.
> 2. **Static sites: drop tests for content, not for the whole project**: On video-game-guide, the tests cost almost nothing: Qwen wrote them and passed on the first attempt in all five developer tickets, for free. They also caught little: what M1's review found (fixed by m1-05b) no test had caught. But the site isn't all content: `guide.js` picks classes and suggests a team, and that is real logic worth testing. So a project lists its content paths (for video-game-guide: the data files, the stylesheets and the images), and a ticket that changes only those writes no test. Scripts keep their tests. Every project keeps today's rule until its lead adds that line.
>    Action: ADR 61 items 6–8; ticket f366-02.
> 3. **Why the project lists them, not the file type**: Going by file type (.css, .json, .html) looks simpler, but in a Django project like Softfield a .html file is a template with logic in it. Only the project knows which of its files are pure content, so the list goes in its settings file, `.softfield/project.toml`.
>    Action: ADR 61, under "Alternatives turned down".
> 4. **The risk**: Two kinds of ticket now skip a test rule: one wrongly marked as a refactor, or a content path that hides logic. Only the planner can mark a refactor, and only the lead writes a project's content list. Every test on main still has to pass, and the review reads each change. On a no-tests ticket, a change to any file outside the content paths fails the checks.
>    Action: ADR 61 items 1, 4, 7 and 8.
> 5. **Two lead tickets, one after the other**: f366-01 is unchanged except for the new test rule from point 1. The new f366-02 adds the content list, allows a ticket to list no tests, and adds the check behind it. It waits for f366-01 because both edit the same files. Video-game-guide's own content list is added by its lead at its next plan, not by this card.
>    Action: f366-01-refactor-tickets-skip-fail-on-main, f366-02-content-needs-no-tests.
>
> Proposals:
> - ADR 61: A refactor keeps its tests, and a static site's content needs none (adr)
> - F366: two lead tickets, after ADR 61 (plan)
