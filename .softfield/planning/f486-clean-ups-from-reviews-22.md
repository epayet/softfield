# F486: Clean-ups from reviews: mock-up path helpers, the disk tests' made-up folders

The planning thread behind F486's plan, oldest first, as it was when the owner approved it.

## The owner, 2027-01-02 09:39

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2027-01-02 10:02

> F37's review already did half of this card: the names and the double sort. Two small developer tickets cover the rest, and nothing changes on any page. I need nothing from you.
>
> 1. **The names and the double sort are already done**: F37's review (commit e676a7ff, 2 January) made the proposal page use the shared function for the names of cards, tickets and ADRs, and removed the first sort of the key points. That covers the whole second note and half of the first.
>    Action: Nothing to build for these; the card's doc names the commit.
> 2. **The code that reads a mock-up's path moves to the page that uses it**: It still sits in the desk's module, though only the proposal's review page uses it. It moves word for word, about 3 lines less. Existing tests already cover a mock-up that opens, one that is gone and one with an old path.
>    Action: One developer ticket, a refactor.
> 3. **The disk tests get one helper for their made-up folders**: All nine hand-written calls are still there. One helper fills in the made-up folders, and each test passes only what it is about. One of the nine reads this machine's real list of processes today; with the helper it reads a made-up one, as a test should.
>    Action: One developer ticket that changes tests only.
>
> Proposals:
> - Clean-ups from reviews: mock-up path helpers and the disk tests (plan)
