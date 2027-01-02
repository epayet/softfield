# Milestone F486: Clean-ups from reviews: mock-up path helpers, the disk tests' made-up folders

> **State:** ready · **Origin:** review · **From:** F165 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Notes
- Simpler: `proposal_review` in `factory_dashboard/proposal.py` sorts the key points twice and throws the first result away, and the helpers that read a mock-up's path sit in `factory_dashboard/planning.py` though only this page uses them; drop the first sort and move the helpers, about 3 lines less. From F165's review.
- Simpler: `proposal_review` in `factory_dashboard/proposal.py` builds the names of cards, tickets and ADRs by hand where `_names` in `factory_dashboard/thread_messages.py` does it already, and sorts the key points twice; call `_names` and drop the first sort, about 12 lines less. From F207's review.
- Simpler: in `tests/runner/test_look.py`, nine calls of `look.disk` spell out the same made-up folders by hand; let them use one small helper that fills those in, about 15 lines less. From F427's review.

## Expected outcome
Nothing changes on any page. The code that reads a mock-up's path sits with the one page that uses it, and a test of `softfield look disk` names only the folders it is about.

## Done when
- the mock-up path helpers are in `factory_dashboard/proposal.py` only, and every mock-up opens as before, old paths included (f486-01)
- `tests/runner/test_look.py` calls `look.disk` in one helper, and every test checks what it did (f486-02)
- all gates pass

## What I found (2027-01-02)
- **Half of this is done already.** F37's review (commit e676a7ff, 2027-01-02) made `proposal_review` call `_names` from `factory_dashboard/thread_messages.py` and removed the first sort of the key points. That is the whole of the second note and the first half of the first.
- **The mock-up helpers are still in `factory_dashboard/planning.py`** (lines 723 to 740): `_MOCKUP_RE`, `_OLD_MOCKUP_RE` and `_resolve_mockup_path`. Only `factory_dashboard/proposal.py` uses them, and no test imports them. Moving them saves about 3 lines.
- **`_ADR_NUMBER` and `_adr_waits` stay:** the desk uses both (in `_part_name` and `_proposal_words`).
- **What guards the move:** four tests in `tests/factory_dashboard/test_proposal.py`: the mock-up route, a mock-up gone, an old path that resolves, and a plan with no mock-up.
- **The nine calls of `look.disk`** are all there, in `tests/runner/test_look.py` only. One, in `test_disk_writes_nothing`, passes no `proc` and so reads the machine's real `/proc`; with the helper it reads a made-up one.
- **Who builds them:** neither file is protected. `factory_dashboard/planning.py` has no route of its own, so the move touches one page's module only and bug-57 (a developer ticket keeps to one page) wouldn't refuse it.
- **Waiting tickets in the same files** change other functions: f112-01, f211-03, f211-04, f211-05, f178-03, f448-04 and f478-02 on the dashboard, f349-01, f356-01, f421-02 and f474-02 in `tests/runner/test_look.py`. Any order works.

## Decisions
- **D1.** Nothing is built for the names or the sort: main has both.
- **D2.** The two patterns and `_resolve_mockup_path` move to `factory_dashboard/proposal.py` word for word.
- **D3.** `_disk` in `tests/runner/test_look.py` fills in every made-up place, and a test passes only what it is about.
- **Builds on** the code that is there; the helper replaces nine hand-written lists of folders.

## Tickets
- f486-01-mockup-paths-read-where-used (developer, difficulty 2, refactor): D2
- f486-02-disk-tests-share-their-folders (developer, difficulty 2, tests only): D3

Neither waits for the other.
