# F482: Clean-ups from reviews: blocked ticket tests, planner prompt tests

The planning thread behind F482's plan, oldest first, as it was when the owner approved it.

## The owner, 2027-01-02 09:35

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2027-01-02 09:41

> Two of the three clean-ups are planned, as two tests-only developer tickets. The third, the wait plate written twice, is already a ready ticket on F451, so it gets none here. Nothing needed from you.
>
> 1. **The wait plate is already being fixed on another card**: The "lead tickets wait until about …" plate is still written twice, but F451, Clean-ups from reviews: lead tickets' numbers, Claude's week, the wait plate, has a ready ticket that makes this exact change. It also adds a test for a week with no reserve. Only that one line is the same on both cards, so I don't merge them.
>    Action: No ticket here; F451's ticket builds it.
> 2. **Blocked tickets' tests: shared helpers, and one new small one**: Five tests of a blocked ticket's page write its rows by hand, and eight tests of the desk write a thread's messages by hand. They will use the two helpers the note names. Those don't cover a message on its own, so the ticket adds one small helper for that. One bug ticket's test stays by hand, because it checks a different reason.
>    Action: One developer ticket, tests only: no test removed, no check changed.
> 3. **Planner prompts' tests: the pair named once, filled in one way**: Twelve tests repeat the same pair of prompts as their list, and ten calls fill a prompt in with dummy values. The pair, its labels and the dummy values each get one place at the top of the file.
>    Action: One developer ticket, tests only: no test removed, no check changed.
>
> Proposals:
> - F482 plan: 2 tickets (plan)
