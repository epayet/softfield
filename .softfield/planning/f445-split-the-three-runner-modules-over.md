# F445: Split the runner's three oversized modules by what each part does

The planning thread behind F445's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:58

> Plan this card.

## The lead, 2026-12-26 15:40

> The plan is ten lead tickets, almost all of them pure moves, which bring the three files under the limit and off the list. The tickets pass pre-flight, and no code has changed yet.
>
> 1. **Where the code goes**: The session gives up two parts: running one Claude job, and a run's life (opening, heartbeat, your skip, pause and Run this now, closing). The scheduler gives up three: choosing the next ticket, the factory's plan shown on the Queue page, and how Softfield follows its own main. The requests give up four: a card's thread, the board's order and fast lane, approvals and merges, and planting. That makes eight new modules, each with its own test file; following main goes into the existing `runner/self_update.py`.
>    Action: Nine move tickets, one after the other, with a short check of the plan halfway.
> 2. **Cut further than the limit needs**: A smaller plan could stop just under 2,000 lines, but it wouldn't last. In the past month the scheduler grew by about 990 lines, the requests by 650 and the session by 550. So each of the three should land between about 1,150 and 1,500 lines, which leaves room for months at most of those rates, though less for the scheduler.
>    Action: The tickets aim for those sizes, and the last one records what was reached.
> 3. **Cost and risk**: F290, Split runner/loop.py into one module per job kind, was about the same size: nine tickets, $26.89 and 136 minutes of jobs. I expect about the same here. The main risk is a test that still replaces a function in its old place and so checks nothing. Each ticket names the known cases, and no test may change beyond its imports and those targets.
>    Action: Nothing to do.
> 4. **I'd run it early**: 39 ready tickets list one of these files or its test file, and each move corrects the tickets that name what it moved. Until the split is done, the size check ignores all three files, so they keep growing. The cost of going early is that your feature cards wait behind roughly two to three hours of moves.
>    Action: I recommend placing this card near the top of the board, ahead of the other runner work.
> 5. **What stays for the other two cards**: The scheduler's test file has 11,252 lines and will still be over its limit, because the tests that drive the scheduler stay with it. That belongs to F446, Split the six test files over the 4,000-line limit. This card should bring the requests' test file under its limit. F447, Remove the imports of our own modules that sit inside functions, is also easier afterwards; this card removes two of those imports on the way.
>    Action: Plan F446 and F447 once this card is built.
>
> Proposals:
> - Split the runner's three oversized modules (plan)
