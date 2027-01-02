# Milestone F486: Clean-ups from reviews: mock-up path helpers, the disk tests' made-up folders

> **State:** idea · **Origin:** review · **From:** F165 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Notes
- Simpler: `proposal_review` in `factory_dashboard/proposal.py` sorts the key points twice and throws the first result away, and the helpers that read a mock-up's path sit in `factory_dashboard/planning.py` though only this page uses them; drop the first sort and move the helpers, about 3 lines less. From F165's review.
- Simpler: `proposal_review` in `factory_dashboard/proposal.py` builds the names of cards, tickets and ADRs by hand where `_names` in `factory_dashboard/thread_messages.py` does it already, and sorts the key points twice; call `_names` and drop the first sort, about 12 lines less. From F207's review.
- Simpler: in `tests/runner/test_look.py`, nine calls of `look.disk` spell out the same made-up folders by hand; let them use one small helper that fills those in, about 15 lines less. From F427's review.
